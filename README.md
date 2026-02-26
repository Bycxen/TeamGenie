# Agent Helloworld - AI 智能分隊助手 ⚡

這是一個基於 LLM Agent 與 FastAPI 打造的「AI 智能分隊助手」展示專案。使用者可以輸入玩家名單與特殊分隊條件（例如：Alice 與 Bob 不能同隊），系統將透過大型語言模型 (LLM) 呼叫後端工具，自動處理分配隊伍的邏輯。

## 🌟 專案特色

- **LLM Agent 核心**：採用 Llama-3.3-70b 模型（透過 Groq API），具備理解自然語言與呼叫工具 (Function Calling) 的能力。
- **FastAPI 後端**：提供高速、輕量化的 RESTful API + WebSocket 即時通訊。
- **即時多人房間系統**：
  - 🏠 **建立房間** — 主持人建立房間，產生邀請連結 & QR Code
  - 📋 **快速分享** — 主持人介面提供一鍵複製「房號」與「邀請連結」，方便分享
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
| `.env.example` | 環境變數範本（API Key、CORS 設定） |
| `pyproject.toml` / `uv.lock` | 套件與相依性管理設定檔 |

## 🚀 快速開始

### 1. 安裝依賴環境

此專案使用 [uv](https://github.com/astral-sh/uv) 管理套件：

```bash
uv sync
```

主要相依套件：`fastapi`, `uvicorn`, `openai`, `pydantic`, `websockets`, `qrcode[pil]`

### 2. API 金鑰設定

專案使用環境變數管理 API 金鑰，避免硬編碼在程式碼中：

```bash
# 複製環境變數範本
cp .env.example .env

# 編輯 .env 檔，填入你的 Groq API Key
# GROQ_API_KEY=gsk_your_actual_key_here
```

也可以直接設定環境變數：

```bash
# Linux / macOS
export GROQ_API_KEY="gsk_your_key_here"

# Windows PowerShell
$env:GROQ_API_KEY = "gsk_your_key_here"
```

可用的環境變數：

| 變數 | 必填 | 說明 |
|------|------|------|
| `GROQ_API_KEY` | ✅ | Groq API 存取金鑰 |
| `OPENAI_BASE_URL` | ❌ | 自訂 LLM 端點（預設 Groq） |
| `CORS_ORIGINS` | ❌ | 允許的跨域來源（逗號分隔，預設 `*`） |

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

## 🛡️ 安全與架構特點

- **API 金鑰安全**：所有機密資訊透過環境變數管理，不會寫入程式碼。
- **XSS 防護**：所有使用者輸入均透過 `textContent` 插入 DOM，避免 `innerHTML` 注入攻擊。
- **非阻塞架構**：AI 分隊運算透過 `asyncio.to_thread` 卸載到執行緒池，不會阻塞 FastAPI 事件迴圈。
- **房間自動清理**：每小時自動清理超過 2 小時未活動的房間，避免記憶體洩漏。
- **WebSocket 驗證**：連線時驗證玩家是否存在於房間中。
- **剪貼簿相容**：複製功能優先使用 `navigator.clipboard`（HTTPS），在 HTTP/區網環境下自動 fallback 至 `execCommand`，確保手機和電腦均可正常複製。

## 🛠️ 開發與延伸說明

- `generate_balanced_teams` 函數支援多種限制：`disallowed_pairs`（不可同隊）、`forced_together`（強制同隊）、`tag_balance`（標籤平衡分散）。最多重試 10,000 次尋找最佳分配。
- LLM Agent 迴圈設有最多 **10 次迭代**上限，防止因 API 異常導致的無限循環。
- 主持人可為玩家標記 🔴🔵🟢🟡⭐💎 等標籤，標籤資訊會自動注入 AI prompt。所有分隊規則透過自然語言輸入，AI 自動理解並執行。
- WebSocket 使用 `ConnectionManager` 模式，每個房間維護獨立的連線池，斷線自動清理。WebSocket 端點遵循協議規範，在驗證前先 `accept()` 再 `close()`。
- 房間清理依 **最後活動時間**（`last_activity`）計算，而非建立時間，確保活躍房間不會被誤刪。
- 若需調整 Agent 的系統提示詞，可修改 `main.py` 內的 `system_prompt`。

> **💡 手機端連線測試注意事項**：
> 確保手機與電腦在同一區域網路，並透過電腦的區網 IP 開啟頁面即可。QR Code 內的連結會自動使用正確的網址。

## 📋 變更記錄

### 2026-02-26 — 預設分隊規則調整

- **`main.py`** — 當主持人未輸入任何分隊指令時，系統現在預設以 **2 人一組** 進行分隊（原為「分成 2 隊」）。此行為在三個層次同步生效：
  1. `generate_balanced_teams`：`else` 分支改為 `team_size = 2`（以人數決定組數）
  2. `run_agent` 的 `system_prompt`：加入「未指定分隊規則時，預設每隊 2 人」的提示
  3. `/api/rooms/{room_id}/sort`：當 `user_message` 為空白時，自動補入「預設 2 人一組」指令，確保 AI 取得完整語境
- **`host.html`** — 分隊指令輸入框改為**選填**：移除「未填不可送出」的前端驗證，`placeholder` 同步說明「可留空，預設 2 人一組」，讓主持人可直接按下「開始分隊」使用系統預設規則。

### 2026-02-26 — 程式碼審查修正

- **`main.py`** — 所有錯誤回應（join / tag / sort / update-teams / update-match / qrcode）現在回傳正確的 HTTP 4xx/5xx 狀態碼，而非 200 OK，讓前端能夠正確偵測錯誤。
- **`main.py`** — QR Code 端點移除硬編碼的 `localhost:8000` 後備值；`base_url` 現為必填參數，回傳 400 Bad Request 若未提供。
- **`main.py`** — WebSocket 初始狀態傳送失敗時記錄錯誤日誌，而非無聲吞掉例外。
- **`room_manager.py`** — `join_room` 改為大小寫不區分的重複名稱檢查（"Alice" 與 "alice" 不再視為不同人），並去除名稱前後空白。
- **`room_manager.py`** — 新增 `RoomConnectionManager.close_room()` 公開方法；`cleanup_stale_rooms` 改呼叫此方法，不再直接存取私有屬性 `_connections`。
- **`index.html` / `join.html`** — 加入 `res.ok` 判斷，正確處理後端回傳的 HTTP 4xx 錯誤狀態。
- **`host.html` / `participant.html`** — 比賽輪次標籤修正：1 場 → 決賽，2 場 → 準決賽，3 場以上 → 預選賽（原邏輯 `<= 2` 誤將 1 場也標為「第一輪」）。

### 2026-02-26 — 程式碼精簡與架構重構 (Code Simplifier)

- **`main.py`** — 簡化 `generate_balanced_teams` 內的驗證限制邏輯 (`_check_constraints`)，導入 `set` (`issubset`) 進行交集比對，取代多層迴圈與過度複雜的陣列搜索，提升效能與可讀性。
- **`main.py`** — 優化 `_tag_score` 標籤分數計算方式，直接使用陣列長度與 `set` 唯一值長度差值 (`len(tags) - len(set(tags))`) 計算重複標籤數，取代字典迴圈計數，大幅提升程式優雅度。
- **`main.py`** — 簡化回傳隊伍資料的 JSON 結構生成迴圈，採用 List Comprehension 單行優雅返回。
- **`host.html`** — 精簡 `generateBracket` 內的對戰組合陣列產生邏輯，利用 `JSON.stringify` 自動忽略 `undefined` 屬性的特性，移除冗餘的 `if` 判斷。
