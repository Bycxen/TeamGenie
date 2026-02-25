# Agent Helloworld - AI 智能分隊助手 ⚡

這是一個基於 LLM Agent 與 FastAPI 打造的「AI 智能分隊助手」展示專案。使用者可以輸入玩家名單與特殊分隊條件（例如：Alice 與 Bob 不能同隊），系統將透過大型語言模型 (LLM) 呼叫後端工具，自動處理分配隊伍的邏輯。

## 🌟 專案特色

- **LLM Agent 核心**：採用 Llama-3.3-70b 模型（透過 Groq API），具備理解自然語言與呼叫工具 (Function Calling) 的能力。
- **FastAPI 後端**：提供高速、輕量化的 RESTful API，負責處理前端請求並協調 LLM 與本地端工具的互動。
- **現代化前端介面**：深色主題 + glassmorphism 風格的單頁應用，支援三大互動功能：
  - 🎯 **視覺化隊伍卡片** — 直覺查看分組結果
  - 🔀 **拖曳微調** — Drag & Drop 拖曳玩家在隊伍間移動（支援桌面 & 手機觸控）
  - ⚔️ **比賽模式** — 勾選隊伍、一鍵生成對戰配對表
- **前後端分離與 CORS 支援**：已設定跨來源資源共用 (CORS)，方便前端隨時與後端 API 介接溝通。

## 📂 檔案目錄結構

- `main.py`：FastAPI 伺服器程式碼，包含 API 路由設計（v1 純文字 / v2 結構化 JSON）、Agent 思考流程迴圈以及 Function definitions。
- `index.html`：前端使用者介面，提供隊伍卡片、拖曳調整、比賽配對等互動功能。
- `pyproject.toml` & `uv.lock`：專案的套件與相依性管理設定檔。

## 🚀 快速開始

### 1. 安裝依賴環境

此專案使用 [uv](https://github.com/astral-sh/uv) 管理套件。在專案目錄下執行同步指令安裝依賴：

```bash
uv sync
```
*(主要相依套件包含：`fastapi`, `uvicorn`, `openai`, `pydantic` 等)*

### 2. API 金鑰設定

專案中的 `main.py` 預設使用了 Groq API。請確保您的環境可以連線至該服務。若需要更換 API Key 或切換為真正的 OpenAI，可直接在 `main.py` 中修改 `OpenAI(...)` 客戶端的初始化設定。

### 3. 啟動 FastAPI 伺服器

請在專案根目錄下使用 `uvicorn` 來啟動後端：

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
後端啟動後，API 服務將運行在 `http://127.0.0.1:8000` 或您的區網 IP。

### 4. 開啟 Web 介面並測試

1. 直接使用瀏覽器雙擊打開 `index.html`。
2. 在輸入框中輸入您的分隊需求，例如：
   > 「幫我把 Alice, Bob, Charlie, Dave, Eve, Frank 分成三隊」
3. 點擊「開始分隊 ✨」，等待 AI 思考後即可看到視覺化的隊伍卡片。
4. **拖曳微調**：將玩家名牌拖到其他隊伍即可調整分組。
5. **開始比賽**：勾選至少 2 支隊伍後，點擊「開始比賽 🏆」產生對戰配對表。

## 🔌 API 端點

| 端點 | 方法 | 說明 |
|------|------|------|
| `/api/v1/sort-teams` | POST | 回傳純文字結果 (向下相容) |
| `/api/v2/sort-teams` | POST | 回傳結構化 JSON (隊伍陣列)，供新 UI 使用 |

### v2 回應格式範例
```json
{
  "status": "success",
  "data": {
    "message": "AI 的回覆說明",
    "teams": [
      { "name": "第 1 隊", "players": ["Alice", "Charlie"] },
      { "name": "第 2 隊", "players": ["Bob", "Dave"] }
    ]
  }
}
```

## 🛠️ 開發與延伸說明

- `generate_balanced_teams` 函數會隨機打亂玩家並嘗試滿足限制條件，最多重試 10,000 次。
- 若需調整系統對話的背景設定（Agent 的 Persona），可以修改 `main.py` 內的 `messages` 初始化系統提示詞 (System Prompt)。

> **💡 手機端連線測試注意事項**：
> 前端會自動使用 `window.location.hostname` 作為 API 的主機位址。只需確保手機與電腦在同一區域網路，並透過電腦的區網 IP 開啟 `index.html` 即可。
