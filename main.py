import json
import re
from openai import OpenAI
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# 初始化 OpenAI 客戶端 (請確保你有設定 OPENAI_API_KEY 環境變數)
client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key="REDACTED"
)

import math
import random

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
        # 複製一份名單進行洗牌以保護原始輸入
        shuffled_players = players[:]
        random.shuffle(shuffled_players)
        
        # 進行分組
        teams = [shuffled_players[i:i + team_size] for i in range(0, total_players, team_size)]
        
        # 檢查限制條件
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
                
        # 如果當前分組有效，就回傳結果
        if valid:
            result_teams = []
            for i, team in enumerate(teams):
                result_teams.append({"name": f"第 {i+1} 隊", "players": team})
            return {"teams": result_teams}
            
    return {"teams": [], "error": "無法找到滿足所有條件的分隊方式，請放寬條件或稍微調整名單。"}

def run_agent(user_message):
    # 初始化對話歷史紀錄 (Agent 的短期記憶)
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

    last_tool_result = None  # 保留最後一次工具呼叫的結構化結果

    # 進入 Agent 思考與行動的迴圈
    while True:
        # 1. 思考 (Thought)：把目前的對話紀錄與可用的工具交給 LLM
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile", # 使用輕量模型即可測試
            messages=messages,
            tools=tools
        )
        
        response_message = response.choices[0].message
        messages.append(response_message) # 把 LLM 的回覆存入記憶中

        # 2. 判斷：LLM 是否決定呼叫工具？
        tool_calls = response_message.tool_calls
        
        if tool_calls:
            # 3. 行動 (Action)：LLM 決定要使用工具
            for tool_call in tool_calls:
                function_name = tool_call.function.name
                function_args = json.loads(tool_call.function.arguments)
                
                print(f"[系統日誌] Agent 決定呼叫工具：{function_name}")
                print(f"[系統日誌] 傳入參數：{function_args}")
                
                # 實際在 Python 中執行函數
                if function_name == "generate_balanced_teams":
                    function_result = generate_balanced_teams(
                        players=function_args.get("players", []),
                        num_teams=function_args.get("num_teams"),
                        team_size=function_args.get("team_size"),
                        disallowed_pairs=function_args.get("disallowed_pairs")
                    )
                    last_tool_result = function_result
                
                # 4. 觀察 (Observation)：把函數執行的結果加回對話紀錄，讓 LLM 看見
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": json.dumps(function_result, ensure_ascii=False),
                })
            
            # 迴圈會繼續，LLM 會看到工具執行結果，並進行下一步思考
            
        else:
            # 如果沒有要呼叫工具，代表 LLM 已經得到足夠資訊，產出了最終回答
            return {
                "content": response_message.content,
                "teams_data": last_tool_result
            }

# 測試執行
# run_agent("幫我把 Alice, Bob, Charlie, Dave 分兩隊，但記得 Alice 拒絕跟 Bob 同隊")

# 初始化 FastAPI 應用
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允許所有來源 (開發時方便，上線可設成你的網域)
    allow_credentials=True,
    allow_methods=["*"],  # 允許所有方法 (GET, POST, OPTIONS...)
    allow_headers=["*"],
)

# 定義手機端傳過來的資料格式 (JSON)
class SortTeamRequest(BaseModel):
    user_message: str

# 建立一個 POST 路由，讓 APP 呼叫 (v1 保持相容)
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


# v2 API — 結構化 JSON 回傳，供新 UI 使用
@app.post("/api/v2/sort-teams")
async def api_sort_teams_v2(request: SortTeamRequest):
    try:
        agent_result = run_agent(request.user_message)
        content = agent_result["content"] or ""
        teams_data = agent_result.get("teams_data")

        # 優先使用工具直接回傳的結構化資料
        if teams_data and isinstance(teams_data, dict) and teams_data.get("teams"):
            teams = teams_data["teams"]
        else:
            # 備用：嘗試從 LLM 回覆中解析 [TEAMS_JSON] 標記
            parsed = _extract_teams_json(content)
            teams = parsed["teams"] if parsed and "teams" in parsed else []

        # 清理 content 中的 JSON 標記，只保留人類可讀的文字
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