import asyncio
import json
import os
import re
import io
import math
import random
import time
import hashlib
import datetime
from contextlib import asynccontextmanager
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse
from fastapi import status as http_status
from openai import OpenAI
from pydantic import BaseModel, Field
from typing import Optional, List

from room_manager import room_manager

# 初始化 OpenAI 客戶端（需要設定 GROQ_API_KEY 環境變數）
_api_key = os.environ.get("GROQ_API_KEY")
if not _api_key:
    raise EnvironmentError(
        "GROQ_API_KEY 環境變數未設定。請在 .env 檔案或系統環境中加入 GROQ_API_KEY=<your_key>"
    )
client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "https://api.groq.com/openai/v1"),
    api_key=_api_key,
)

tools = [
    {
        "type": "function",
        "function": {
            "name": "generate_balanced_teams",
            "description": "根據玩家名單、隊伍數量與每隊人數，將玩家分配成多個隊伍，並符合不能同隊、強制同隊、男女平均等限制。",
            "parameters": {
                "type": "object",
                "properties": {
                    "players": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "所有參與遊戲的玩家名單（僅名字）"
                    },
                    "num_teams": {
                        "type": "integer",
                        "description": "期望的總隊伍數量。如果使用者說'分成兩隊'，此值為 2。可選填。"
                    },
                    "team_size": {
                        "type": "integer",
                        "description": "期望每個隊伍的人數。如果使用者說'2人一隊'，此值為 2。可選填。"
                    },
                    "disallowed_pairs": {
                        "type": "array",
                        "items": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "description": "不能同隊的玩家配對列表，例如 [['Alice', 'Bob']]"
                    },
                    "forced_together": {
                        "type": "array",
                        "items": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "description": "必須同隊的玩家配對列表，例如 [['Alice', 'Bob']]"
                    }
                },
                "required": ["players"]
            }
        }
    }
]




def generate_balanced_teams(players, num_teams=None, team_size=None,
                            disallowed_pairs=None, forced_together=None,
                            tag_balance=False, player_tags=None):
    if disallowed_pairs is None:
        disallowed_pairs = []
    if forced_together is None:
        forced_together = []
    if player_tags is None:
        player_tags = {}

    if not isinstance(players, list) or len(players) == 0:
        return {"teams": [], "error": "玩家名單為空或格式錯誤。"}

    total_players = len(players)
    if team_size:
        num_teams = math.ceil(total_players / team_size)
    elif num_teams:
        team_size = math.ceil(total_players / num_teams)
    else:
        # 預設：2 人一組
        team_size = 2
        num_teams = math.ceil(total_players / team_size)

    print(f"[後端執行] 收到玩家名單: {players}")
    print(f"[後端執行] 隊伍數: {num_teams}, 每隊人數: {team_size}")
    print(f"[後端執行] 不可同隊: {disallowed_pairs}")
    print(f"[後端執行] 強制同隊: {forced_together}")
    print(f"[後端執行] 標籤平衡: {tag_balance}")

    # --- helper: 驗證限制 ---
    def _check_constraints(teams):
        team_sets = [{str(p).strip().lower() for p in team} for team in teams]
        game_players = set().union(*team_sets)

        # 不可同隊
        for pair in disallowed_pairs:
            if len(pair) == 2:
                p1, p2 = str(pair[0]).strip().lower(), str(pair[1]).strip().lower()
                if any(p1 in t and p2 in t for t in team_sets):
                    return False

        # 強制同隊
        for pair in forced_together:
            if len(pair) >= 2:
                pair_lower = {str(p).strip().lower() for p in pair}
                first = str(pair[0]).strip().lower()
                if first in game_players and not any(pair_lower.issubset(t) for t in team_sets):
                    return False
        return True

    normalized_tags = {str(k).strip().lower(): v for k, v in player_tags.items()} if tag_balance else {}

    # --- helper: 標籤分散分數（越低越好）---
    def _tag_score(teams):
        if not tag_balance:
            return 0
        score = 0
        for team in teams:
            tags = [normalized_tags.get(str(p).strip().lower()) for p in team if normalized_tags.get(str(p).strip().lower())]
            score += len(tags) - len(set(tags))
        return score

    best_teams = None
    best_score = float('inf')

    for _ in range(10000):
        shuffled_players = players[:]
        random.shuffle(shuffled_players)
        teams = [shuffled_players[i:i + team_size] for i in range(0, total_players, team_size)]

        if not _check_constraints(teams):
            continue

        if not tag_balance:
            return {"teams": [{"name": f"第 {i+1} 隊", "players": team} for i, team in enumerate(teams)]}

        score = _tag_score(teams)
        if score < best_score:
            best_score = score
            best_teams = [t[:] for t in teams]
        if score == 0:
            break

    if best_teams:
        return {"teams": [{"name": f"第 {i+1} 隊", "players": team} for i, team in enumerate(best_teams)]}

    return {"teams": [], "error": "無法找到滿足所有條件的分隊方式，請放寬條件或稍微調整名單。"}

def run_agent(user_message, player_tags=None):
    system_prompt = (
        "你是一個專業的遊戲數據分析助理。請利用工具查詢玩家數據後再回答問題。\n"
        "預設規則：若使用者未指定分隊人數或隊伍數，請以『每隊 2 人（2人一組）』作為預設值呼叫工具。\n"
        "重要：當你使用工具完成分隊後，請在回覆的最後附上結構化的 JSON 資料，"
        "格式為 [TEAMS_JSON]{...}[/TEAMS_JSON]，JSON 內容就是工具回傳的原始結構。"
        "例如：[TEAMS_JSON]{\"teams\":[{\"name\":\"第 1 隊\",\"players\":[\"Alice\",\"Bob\"]}]}[/TEAMS_JSON]"
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message}
    ]

    print(f"使用者：{user_message}\n" + "-"*30)

    last_tool_result = None
    MAX_ITERATIONS = 10  # Guard against infinite loops

    for _ in range(MAX_ITERATIONS):
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            tools=tools
        )

        response_message = response.choices[0].message
        messages.append(response_message)

        tool_calls = response_message.tool_calls

        if tool_calls:
            for tool_call in tool_calls:
                function_name = tool_call.function.name
                try:
                    function_args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    function_args = {}

                print(f"[系統日誌] Agent 決定呼叫工具：{function_name}")
                print(f"[系統日誌] 傳入參數：{function_args}")

                if function_name == "generate_balanced_teams":
                    function_result = generate_balanced_teams(
                        players=function_args.get("players", []),
                        num_teams=function_args.get("num_teams"),
                        team_size=function_args.get("team_size"),
                        disallowed_pairs=function_args.get("disallowed_pairs"),
                        forced_together=function_args.get("forced_together"),
                        tag_balance=bool(player_tags),
                        player_tags=player_tags,
                    )
                    last_tool_result = function_result
                else:
                    function_result = {"error": f"未知的工具：{function_name}"}

                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": json.dumps(function_result, ensure_ascii=False),
                })

        else:
            return {
                "content": response_message.content or "",
                "teams_data": last_tool_result,
            }

    # Fallback if MAX_ITERATIONS reached
    return {
        "content": "AI 回應超過最大迭代次數，請重試。",
        "teams_data": last_tool_result,
    }

# ═══════════════════════════════════════════════════════
# FastAPI 應用
# ═══════════════════════════════════════════════════════

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 定期清理過期房間（每小時清理超過 2 小時未活動的房間）
    task = asyncio.create_task(_periodic_room_cleanup())
    yield
    task.cancel()


async def _periodic_room_cleanup():
    while True:
        await asyncio.sleep(3600)
        await room_manager.cleanup_stale_rooms()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ───────────────────────────────────────
# 原有 API (保持向下相容)
# ───────────────────────────────────────

class SortTeamRequest(BaseModel):
    user_message: str

@app.post("/api/v1/sort-teams")
async def api_sort_teams(request: SortTeamRequest):
    try:
        agent_result = await asyncio.to_thread(run_agent, request.user_message)
        return {
            "status": "success",
            "data": {
                "result": agent_result["content"]
            }
        }
    except Exception as e:
        return JSONResponse(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"status": "error", "message": str(e)},
        )


def _extract_teams_json(text):
    """從 LLM 回覆中提取 [TEAMS_JSON]...[/TEAMS_JSON] 標記內的 JSON"""
    if not text:
        return None
    match = re.search(r'\[TEAMS_JSON\](.*?)\[/TEAMS_JSON\]', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            return None
    return None


@app.post("/api/v2/sort-teams")
async def api_sort_teams_v2(request: SortTeamRequest):
    try:
        agent_result = await asyncio.to_thread(run_agent, request.user_message)
        content = agent_result["content"]
        teams_data = agent_result.get("teams_data")

        teams = []
        if isinstance(teams_data, dict) and teams_data.get("teams"):
            teams = teams_data["teams"]
        else:
            parsed = _extract_teams_json(content)
            if parsed:
                teams = parsed.get("teams", [])

        clean_content = re.sub(r'\[TEAMS_JSON\].*?\[/TEAMS_JSON\]', '', content, flags=re.DOTALL).strip()

        return {
            "status": "success",
            "data": {
                "message": clean_content,
                "teams": teams
            }
        }
    except Exception as e:
        return JSONResponse(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"status": "error", "message": str(e)},
        )


# ───────────────────────────────────────
# 房間 API (新增)
# ───────────────────────────────────────

class CreateRoomRequest(BaseModel):
    host_name: str = Field(..., max_length=50)
    passcode: str = Field(default="", max_length=50)

class JoinRoomRequest(BaseModel):
    player_name: str = Field(..., max_length=50)

class TagPlayerRequest(BaseModel):
    player_name: str = Field(..., max_length=50)
    tag: str = Field(..., max_length=10)

class RoomSortRequest(BaseModel):
    user_message: str = Field(..., max_length=2000)

class UpdateTeamsRequest(BaseModel):
    teams: List[dict]

class UpdateMatchRequest(BaseModel):
    match: List[dict]


# Anti-Bruteforce State
rate_limit_records = {}  # ip -> list of timestamps

def _generate_passcode(dt_obj) -> str:
    secret = os.environ.get("ADMIN_SECRET")
    if not secret:
        return ""
    date_str = dt_obj.strftime("%Y-%m-%d")
    raw = f"{secret}_{date_str}"
    # SHA256 -> digest -> convert to an 8 digit string
    h = hashlib.sha256(raw.encode()).hexdigest()
    # take first 8 chars of hex, convert to int, then zero-pad to 8 digits
    # easier way: just hash, take int, modulo 10^8
    num = int(h, 16)
    return f"{num % 100000000:08d}"

@app.post("/api/rooms")
async def create_room(request: CreateRoomRequest, fast_req: Request):
    forwarded = fast_req.headers.get("x-forwarded-for")
    ip = forwarded.split(",")[0].strip() if forwarded else (fast_req.client.host if fast_req.client else "unknown")
    now = time.time()
    
    # Clean up old timestamps
    if ip in rate_limit_records:
        rate_limit_records[ip] = [t for t in rate_limit_records[ip] if now - t < 60]
    else:
        rate_limit_records[ip] = []
        
    if len(rate_limit_records[ip]) >= 10:
        return JSONResponse(
            status_code=429,
            content={"status": "error", "message": "請求過於頻繁，請稍後再試。"}
        )

    admin_secret = os.environ.get("ADMIN_SECRET")
    if admin_secret:
        today = datetime.datetime.now()
        yesterday = today - datetime.timedelta(days=1)
        
        valid_codes = [_generate_passcode(today), _generate_passcode(yesterday)]
        
        if request.passcode not in valid_codes:
            # Throttle and record failure
            rate_limit_records[ip].append(now)
            await asyncio.sleep(2)  # Time-delay against brute-force
            return JSONResponse(
                status_code=401,
                content={"status": "error", "message": "房間密碼不正確"}
            )

    host_name = request.host_name.strip()
    if not host_name:
        return JSONResponse(status_code=400, content={"status": "error", "message": "名稱不能為空"})

    room = room_manager.create_room(host_name)
    return {
        "status": "success",
        "data": room.to_dict()
    }


@app.get("/api/rooms/{room_id}")
async def get_room(room_id: str):
    room = room_manager.get_room(room_id)
    if not room:
        return JSONResponse(
            status_code=http_status.HTTP_404_NOT_FOUND,
            content={"status": "error", "message": "房間不存在"},
        )
    return {
        "status": "success",
        "data": room.to_dict()
    }


@app.post("/api/rooms/{room_id}/join")
async def join_room(room_id: str, request: JoinRoomRequest):
    success, error = room_manager.join_room(room_id, request.player_name)
    if not success:
        status_code = http_status.HTTP_404_NOT_FOUND if "不存在" in error else http_status.HTTP_400_BAD_REQUEST
        return JSONResponse(
            status_code=status_code,
            content={"status": "error", "message": error},
        )
    await room_manager.broadcast_room_state(room_id)
    room = room_manager.get_room(room_id)
    return {
        "status": "success",
        "data": room.to_dict()
    }


@app.post("/api/rooms/{room_id}/tag")
async def tag_player(room_id: str, request: TagPlayerRequest):
    """主持人設定玩家標籤"""
    ok = room_manager.set_player_tag(room_id, request.player_name, request.tag)
    if not ok:
        return JSONResponse(
            status_code=http_status.HTTP_404_NOT_FOUND,
            content={"status": "error", "message": "玩家不存在"},
        )
    await room_manager.broadcast_room_state(room_id)
    return {"status": "success"}


@app.post("/api/rooms/{room_id}/leave")
async def leave_room(room_id: str, request: JoinRoomRequest):
    room_manager.leave_room(room_id, request.player_name)
    await room_manager.broadcast_room_state(room_id)
    return {"status": "success"}


@app.post("/api/rooms/{room_id}/sort")
async def sort_room_teams(room_id: str, request: RoomSortRequest):
    """主持人使用自然語言觸發 AI 分隊"""
    room = room_manager.get_room(room_id)
    if not room:
        return JSONResponse(
            status_code=http_status.HTTP_404_NOT_FOUND,
            content={"status": "error", "message": "房間不存在"},
        )

    # 把玩家名單與標籤注入到 AI prompt
    player_infos = []
    player_tags = {}
    for p in room.players:
        player_tags[p.name] = p.tag
        if p.tag:
            player_infos.append(f"{p.name}({p.tag})")
        else:
            player_infos.append(p.name)
    # 若使用者未提供分隊指令，補上預設「2人一組」
    sort_instruction = request.user_message.strip() if request.user_message.strip() else "預設 2 人一組"
    augmented_message = (
        f"目前房間內的玩家有：{', '.join(player_infos)}。\n"
        f"請根據以下指令進行分隊：{sort_instruction}"
    )

    try:
        agent_result = await asyncio.to_thread(run_agent, augmented_message, player_tags)
        content = agent_result["content"] or ""
        teams_data = agent_result.get("teams_data")

        teams = []
        if isinstance(teams_data, dict) and teams_data.get("teams"):
            teams = teams_data["teams"]
        else:
            parsed = _extract_teams_json(content)
            if parsed:
                teams = parsed.get("teams", [])

        clean_content = re.sub(r'\[TEAMS_JSON\].*?\[/TEAMS_JSON\]', '', content, flags=re.DOTALL).strip()

        # 更新房間狀態
        room_manager.update_teams(room_id, teams, clean_content)
        # 廣播給所有人
        await room_manager.broadcast_room_state(room_id)

        return {
            "status": "success",
            "data": {
                "message": clean_content,
                "teams": teams
            }
        }
    except Exception as e:
        return JSONResponse(
            status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"status": "error", "message": str(e)},
        )


@app.post("/api/rooms/{room_id}/update-teams")
async def update_room_teams(room_id: str, request: UpdateTeamsRequest):
    """主持人拖曳調整後同步隊伍"""
    room = room_manager.get_room(room_id)
    if not room:
        return JSONResponse(
            status_code=http_status.HTTP_404_NOT_FOUND,
            content={"status": "error", "message": "房間不存在"},
        )
    room_manager.update_teams(room_id, request.teams, room.ai_message)
    await room_manager.broadcast_room_state(room_id)
    return {"status": "success"}


@app.post("/api/rooms/{room_id}/update-match")
async def update_room_match(room_id: str, request: UpdateMatchRequest):
    """主持人開始比賽，更新對戰配對"""
    room = room_manager.get_room(room_id)
    if not room:
        return JSONResponse(
            status_code=http_status.HTTP_404_NOT_FOUND,
            content={"status": "error", "message": "房間不存在"},
        )
    room_manager.update_match(room_id, request.match)
    await room_manager.broadcast_room_state(room_id)
    return {"status": "success"}


@app.get("/api/rooms/{room_id}/qrcode")
async def get_room_qrcode(room_id: str, base_url: str = ""):
    """產生房間邀請 QR Code PNG 圖片"""
    room = room_manager.get_room(room_id)
    if not room:
        return JSONResponse(
            status_code=http_status.HTTP_404_NOT_FOUND,
            content={"status": "error", "message": "房間不存在"},
        )

    if not base_url:
        return JSONResponse(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            content={"status": "error", "message": "base_url 參數為必填"},
        )

    try:
        import qrcode
        join_url = f"{base_url}/join.html?room={room_id}"
        img = qrcode.make(join_url)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return StreamingResponse(buf, media_type="image/png")
    except ImportError:
        return JSONResponse(
            status_code=http_status.HTTP_501_NOT_IMPLEMENTED,
            content={"status": "error", "message": "qrcode 套件未安裝"},
        )


# ───────────────────────────────────────
# WebSocket 端點
# ───────────────────────────────────────

@app.websocket("/ws/room/{room_id}")
async def websocket_room(websocket: WebSocket, room_id: str, name: str = ""):
    # Must accept() before we can close() with a code — WebSocket protocol requirement
    await websocket.accept()

    room = room_manager.get_room(room_id)
    if not room:
        await websocket.close(code=4004, reason="房間不存在")
        return

    # 驗證玩家是否存在於房間中
    if name and name not in room.player_names():
        await websocket.close(code=4003, reason="未加入此房間")
        return

    await room_manager.ws_manager.connect(room_id, name, websocket)

    # 連線時立刻送出目前房間狀態
    try:
        await websocket.send_text(json.dumps({
            "type": "room_state",
            "data": room.to_dict()
        }, ensure_ascii=False))
    except Exception as e:
        print(f"[WS] 初始狀態傳送失敗 room={room_id} name={name}: {e}")

    try:
        while True:
            # 保持連線，接收客戶端心跳 ping
            data = await websocket.receive_text()
            # 可擴充：接收客戶端事件
            if data == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        room_manager.ws_manager.disconnect(room_id, websocket)


# ───────────────────────────────────────
# 靜態檔案 & 頁面路由
# ───────────────────────────────────────

STATIC_DIR = os.path.dirname(os.path.abspath(__file__))

@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

@app.get("/host.html")
async def serve_host():
    return FileResponse(os.path.join(STATIC_DIR, "host.html"))

@app.get("/join.html")
async def serve_join():
    return FileResponse(os.path.join(STATIC_DIR, "join.html"))

@app.get("/participant.html")
async def serve_participant():
    return FileResponse(os.path.join(STATIC_DIR, "participant.html"))