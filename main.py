import json
import re
import io
import math
import random
from openai import OpenAI
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, List

from room_manager import room_manager

# 初始化 OpenAI 客戶端 (請確保你有設定 OPENAI_API_KEY 環境變數)
client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key="REDACTED"
)

tools = [
    {
        "type": "function",
        "function": {
            "name": "generate_balanced_teams",
            "description": "根據玩家名單、隊伍數量與每隊人數，將玩家分配成多個隊伍，並符合不能同隊等限制。",
            "parameters": {
                "type": "object",
                "properties": {
                    "players": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "所有參與遊戲的玩家名單"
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
                        "description": "不能同隊的玩家配對列表，例如 [['Alice', 'Bob'], ['Eve', 'Frank']]"
                    }
                },
                "required": ["players"]
            }
        }
    }
]

def generate_balanced_teams(players, num_teams=None, team_size=None, disallowed_pairs=None):
    if disallowed_pairs is None:
        disallowed_pairs = []
        
    total_players = len(players)
    if total_players == 0:
        return "玩家名單為空。"
        
    if team_size:
        num_teams = math.ceil(total_players / team_size)
    elif num_teams:
        team_size = math.ceil(total_players / num_teams)
    else:
        num_teams = 2
        team_size = math.ceil(total_players / num_teams)
        
    print(f"[後端執行] 收到玩家名單: {players}")
    print(f"[後端執行] 隊伍數: {num_teams}, 每隊人數: {team_size}")
    print(f"[後端執行] 限制條件: {disallowed_pairs}")
    
    for _ in range(10000):
        shuffled_players = players[:]
        random.shuffle(shuffled_players)
        
        teams = [shuffled_players[i:i + team_size] for i in range(0, total_players, team_size)]
        
        valid = True
        for team in teams:
            team_lower = [str(p).strip().lower() for p in team]
            for pair in disallowed_pairs:
                if len(pair) == 2:
                    p1 = str(pair[0]).strip().lower()
                    p2 = str(pair[1]).strip().lower()
                    if p1 in team_lower and p2 in team_lower:
                        valid = False
                        break
            if not valid:
                break
                
        if valid:
            result_teams = []
            for i, team in enumerate(teams):
                result_teams.append({"name": f"第 {i+1} 隊", "players": team})
            return {"teams": result_teams}
            
    return {"teams": [], "error": "無法找到滿足所有條件的分隊方式，請放寬條件或稍微調整名單。"}

def run_agent(user_message):
    system_prompt = (
        "你是一個專業的遊戲數據分析助理。請利用工具查詢玩家數據後再回答問題。\n"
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

    while True:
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
                function_args = json.loads(tool_call.function.arguments)
                
                print(f"[系統日誌] Agent 決定呼叫工具：{function_name}")
                print(f"[系統日誌] 傳入參數：{function_args}")
                
                if function_name == "generate_balanced_teams":
                    function_result = generate_balanced_teams(
                        players=function_args.get("players", []),
                        num_teams=function_args.get("num_teams"),
                        team_size=function_args.get("team_size"),
                        disallowed_pairs=function_args.get("disallowed_pairs")
                    )
                    last_tool_result = function_result
                
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": json.dumps(function_result, ensure_ascii=False),
                })
            
        else:
            return {
                "content": response_message.content,
                "teams_data": last_tool_result
            }

# ═══════════════════════════════════════════════════════
# FastAPI 應用
# ═══════════════════════════════════════════════════════

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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
        agent_result = run_agent(request.user_message)
        return {
            "status": "success",
            "data": {
                "result": agent_result["content"]
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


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
        agent_result = run_agent(request.user_message)
        content = agent_result["content"] or ""
        teams_data = agent_result.get("teams_data")

        if teams_data and isinstance(teams_data, dict) and teams_data.get("teams"):
            teams = teams_data["teams"]
        else:
            parsed = _extract_teams_json(content)
            teams = parsed["teams"] if parsed and "teams" in parsed else []

        clean_content = re.sub(r'\[TEAMS_JSON\].*?\[/TEAMS_JSON\]', '', content, flags=re.DOTALL).strip()

        return {
            "status": "success",
            "data": {
                "message": clean_content,
                "teams": teams
            }
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


# ───────────────────────────────────────
# 房間 API (新增)
# ───────────────────────────────────────

class CreateRoomRequest(BaseModel):
    host_name: str

class JoinRoomRequest(BaseModel):
    player_name: str

class RoomSortRequest(BaseModel):
    user_message: str

class UpdateTeamsRequest(BaseModel):
    teams: List[dict]

class UpdateMatchRequest(BaseModel):
    match: List[dict]


@app.post("/api/rooms")
async def create_room(request: CreateRoomRequest):
    room = room_manager.create_room(request.host_name)
    return {
        "status": "success",
        "data": room.to_dict()
    }


@app.get("/api/rooms/{room_id}")
async def get_room(room_id: str):
    room = room_manager.get_room(room_id)
    if not room:
        return {"status": "error", "message": "房間不存在"}
    return {
        "status": "success",
        "data": room.to_dict()
    }


@app.post("/api/rooms/{room_id}/join")
async def join_room(room_id: str, request: JoinRoomRequest):
    success, error = room_manager.join_room(room_id, request.player_name)
    if not success:
        return {"status": "error", "message": error}
    # 廣播房間狀態更新
    await room_manager.broadcast_room_state(room_id)
    room = room_manager.get_room(room_id)
    return {
        "status": "success",
        "data": room.to_dict()
    }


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
        return {"status": "error", "message": "房間不存在"}

    # 把房間內所有玩家名單注入到使用者訊息中
    player_names = room.player_names()
    augmented_message = (
        f"目前房間內的玩家有：{', '.join(player_names)}。\n"
        f"請根據以下指令進行分隊：{request.user_message}"
    )

    try:
        agent_result = run_agent(augmented_message)
        content = agent_result["content"] or ""
        teams_data = agent_result.get("teams_data")

        if teams_data and isinstance(teams_data, dict) and teams_data.get("teams"):
            teams = teams_data["teams"]
        else:
            parsed = _extract_teams_json(content)
            teams = parsed["teams"] if parsed and "teams" in parsed else []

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
        return {"status": "error", "message": str(e)}


@app.post("/api/rooms/{room_id}/update-teams")
async def update_room_teams(room_id: str, request: UpdateTeamsRequest):
    """主持人拖曳調整後同步隊伍"""
    room = room_manager.get_room(room_id)
    if not room:
        return {"status": "error", "message": "房間不存在"}
    room_manager.update_teams(room_id, request.teams, room.ai_message)
    await room_manager.broadcast_room_state(room_id)
    return {"status": "success"}


@app.post("/api/rooms/{room_id}/update-match")
async def update_room_match(room_id: str, request: UpdateMatchRequest):
    """主持人開始比賽，更新對戰配對"""
    room = room_manager.get_room(room_id)
    if not room:
        return {"status": "error", "message": "房間不存在"}
    room_manager.update_match(room_id, request.match)
    await room_manager.broadcast_room_state(room_id)
    return {"status": "success"}


@app.get("/api/rooms/{room_id}/qrcode")
async def get_room_qrcode(room_id: str, base_url: str = ""):
    """產生房間邀請 QR Code PNG 圖片"""
    room = room_manager.get_room(room_id)
    if not room:
        return {"status": "error", "message": "房間不存在"}

    try:
        import qrcode
        join_url = f"{base_url}/join.html?room={room_id}" if base_url else f"http://localhost:8000/join.html?room={room_id}"
        img = qrcode.make(join_url)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return StreamingResponse(buf, media_type="image/png")
    except ImportError:
        return {"status": "error", "message": "qrcode 套件未安裝"}


# ───────────────────────────────────────
# WebSocket 端點
# ───────────────────────────────────────

@app.websocket("/ws/room/{room_id}")
async def websocket_room(websocket: WebSocket, room_id: str, name: str = ""):
    room = room_manager.get_room(room_id)
    if not room:
        await websocket.close(code=4004, reason="房間不存在")
        return

    await room_manager.ws_manager.connect(room_id, name, websocket)

    # 連線時立刻送出目前房間狀態
    try:
        await websocket.send_text(json.dumps({
            "type": "room_state",
            "data": room.to_dict()
        }, ensure_ascii=False))
    except Exception:
        pass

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

import os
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