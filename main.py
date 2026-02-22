import json
from openai import OpenAI
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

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
            "description": "根據玩家名單與特殊條件，將玩家平均分配成兩隊。",
            "parameters": {
                "type": "object",
                "properties": {
                    "players": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "所有參與遊戲的玩家名單"
                    },
                    "restrictions": {
                        "type": "string",
                        "description": "使用者提出的特殊限制條件，例如 'Alice 和 Bob 不能同隊'，若無則留空"
                    }
                },
                "required": ["players"]
            }
        }
    }
]

# 你在本機端的對應函數 (可以先用 print 模擬)
def generate_balanced_teams(players, restrictions=""):
    print(f"[後端執行] 收到玩家名單: {players}")
    print(f"[後端執行] 收到限制條件: {restrictions}")
    # 這裡未來會接上你寫好的排序演算法
    # 現在我們先隨便回傳一個假結果讓 Agent 繼續往下走
    return "Team A: Alice, Charlie | Team B: Bob, Dave"

def run_agent(user_message):
    # 初始化對話歷史紀錄 (Agent 的短期記憶)
    messages = [
        {"role": "system", "content": "你是一個專業的遊戲數據分析助理。請利用工具查詢玩家數據後再回答問題。"},
        {"role": "user", "content": user_message}
    ]

    print(f"使用者：{user_message}\n" + "-"*30)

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
                        players=function_args.get("players"),
                        restrictions=function_args.get("restrictions", "")
                    )
                
                # 4. 觀察 (Observation)：把函數執行的結果加回對話紀錄，讓 LLM 看見
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": str(function_result),
                })
            
            # 迴圈會繼續，LLM 會看到工具執行結果，並進行下一步思考
            
        else:
            # 如果沒有要呼叫工具，代表 LLM 已經得到足夠資訊，產出了最終回答
            # print("\nAgent 最終回答：")
            # print(response_message.content)
            # break # 結束迴圈
            return response_message.content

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

# 建立一個 POST 路由，讓 APP 呼叫
@app.post("/api/v1/sort-teams")
async def api_sort_teams(request: SortTeamRequest):
    try:
        # 把手機端傳來的話，丟給我們的 Agent 處理
        agent_result = run_agent(request.user_message)
        
        # 將結果包裝成 JSON 回傳給手機端
        return {
            "status": "success",
            "data": {
                "result": agent_result
            }
        }
    except Exception as e:
        # 錯誤處理，避免後端崩潰
        return {
            "status": "error",
            "message": str(e)
        }