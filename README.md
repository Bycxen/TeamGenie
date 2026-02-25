# Agent Helloworld - AI 智能分隊助手 ⚡

這是一個基於 LLM Agent 與 FastAPI 打造的「AI 智能分隊助手」展示專案。使用者可以輸入玩家名單與特殊分隊條件（例如：Alice 與 Bob 不能同隊），系統將透過大型語言模型 (LLM) 呼叫後端工具，自動處理分配隊伍的邏輯。

## 🌟 專案特色

- **LLM Agent 核心**：採用 Llama-3.3-70b 模型（透過 Groq API），具備理解自然語言與呼叫工具 (Function Calling) 的能力。
- **FastAPI 後端**：提供高速、輕量化的 RESTful API + WebSocket 即時通訊。
- **即時多人房間系統**：
  - 🏠 **建立房間** — 主持人建立房間，產生邀請連結 & QR Code
  - 🚀 **掃碼加入** — 參與者掃 QR Code 或點擊連結輸入名稱即可加入
  - 📡 **即時同步** — 主持人進行分隊、調整隊伍、開始比賽，所有人即時看到最新狀態
- **標籤式配對系統** ✨ **NEW**：
  - 🏷️ **主持人標記** — 為玩家標記 🔴🔵🟢🟡⭐💎 等自訂標籤
  - 🤖 **自然語言驅動** — 所有分隊規則用自然語言輸入，例如：
    > 「2人一組，但 Alex 和 Boris 不可同隊」
    > 「🔴標籤的人要盡量分開」
  - AI 自動理解標籤與條件，智能分組
- **現代化前端介面**：深色主題 + glassmorphism 風格，支援互動功能：
  - 🎯 **視覺化隊伍卡片** — 直覺查看分組結果
  - 🔀 **拖曳微調** — Drag & Drop 拖曳玩家在隊伍間移動（調整會即時同步給所有人）
  - ⚔️ **比賽模式** — 勾選隊伍、一鍵生成對戰配對表

## 📂 檔案目錄結構

| 檔案 | 說明 |
|------|------|
| `main.py` | FastAPI 伺服器：API 路由（v1/v2/房間系統）、WebSocket、Agent 思考流程 |
| `room_manager.py` | 房間狀態管理與 WebSocket 即時廣播模組 |
| `index.html` | 大廳頁面 — 建立房間 / 加入房間入口 |
| `host.html` | 主持人控制台 — QR Code、玩家列表、AI 分隊指令、隊伍管理 |
| `join.html` | 加入房間頁面 — 輸入名稱加入 |
| `participant.html` | 參與者檢視 — 即時顯示分隊結果、個人隊伍、對戰表 |
| `pyproject.toml` / `uv.lock` | 套件與相依性管理設定檔 |

## 🚀 快速開始

### 1. 安裝依賴環境

此專案使用 [uv](https://github.com/astral-sh/uv) 管理套件：

```bash
uv sync
```

主要相依套件：`fastapi`, `uvicorn`, `openai`, `pydantic`, `websockets`, `qrcode[pil]`

### 2. API 金鑰設定

專案中的 `main.py` 預設使用了 Groq API。若需要更換 API Key 或切換為 OpenAI，可直接在 `main.py` 中修改 `OpenAI(...)` 客戶端的初始化設定。

### 3. 啟動 FastAPI 伺服器

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

後端啟動後，所有頁面和 API 服務將運行在 `http://127.0.0.1:8000`。

### 4. 使用流程

1. 開啟 `http://localhost:8000/` → 點擊「建立房間」→ 輸入主持人名稱
2. 主持人頁面會顯示 **房間碼** 和 **QR Code**，將連結分享給參與者
3. 參與者點擊連結或掃描 QR Code → 輸入名稱加入房間
4. 主持人在 AI 分隊輸入框輸入指令，例如：
   > 「分成三隊，但 Alice 不想跟 Bob 同隊」
5. 所有人即時看到分隊結果
6. 主持人可透過拖曳微調隊伍，調整會即時同步
7. 勾選隊伍後點擊「開始比賽 🏆」產生對戰表

## 🔌 API 端點

### 分隊 API（保留相容）

| 端點 | 方法 | 說明 |
|------|------|------|
| `/api/v1/sort-teams` | POST | 回傳純文字結果 |
| `/api/v2/sort-teams` | POST | 回傳結構化 JSON |

### 房間 API（新增）

| 端點 | 方法 | 說明 |
|------|------|------|
| `/api/rooms` | POST | 建立新房間 |
| `/api/rooms/{room_id}` | GET | 取得房間資訊 |
| `/api/rooms/{room_id}/join` | POST | 加入房間 |
| `/api/rooms/{room_id}/leave` | POST | 離開房間 |
| `/api/rooms/{room_id}/sort` | POST | AI 分隊（使用房間內玩家） |
| `/api/rooms/{room_id}/update-teams` | POST | 更新隊伍（拖曳調整同步） |
| `/api/rooms/{room_id}/update-match` | POST | 更新對戰配對 |
| `/api/rooms/{room_id}/qrcode` | GET | 取得 QR Code 圖片 |
| `/ws/room/{room_id}` | WebSocket | 即時連線 |

## 🛠️ 開發與延伸說明

- `generate_balanced_teams` 函數支援多種限制：`disallowed_pairs`（不可同隊）、`forced_together`（強制同隊）、`tag_balance`（標籤平衡分散）。最多重試 10,000 次尋找最佳分配。
- 主持人可為玩家標記 🔴🔵🟢🟡⭐💎 等標籤，標籤資訊會自動注入 AI prompt。所有分隊規則透過自然語言輸入，AI 自動理解並執行。
- WebSocket 使用 `ConnectionManager` 模式，每個房間維護獨立的連線池，斷線自動清理。
- 若需調整 Agent 的系統提示詞，可修改 `main.py` 內的 `system_prompt`。

> **💡 手機端連線測試注意事項**：
> 確保手機與電腦在同一區域網路，並透過電腦的區網 IP 開啟頁面即可。QR Code 內的連結會自動使用正確的網址。
