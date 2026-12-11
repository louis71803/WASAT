# W.A.S.A.T. 系統架構設計書（Architecture Specification）

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **版本**：v1.3（納入多幣別/多帳戶動態查詢、防呆幣別統計，以及 Agent 記帳兩階段二次確認機制）  
> **基準文件**：`docs/PROJECT_BLUEPRINT.md` (v1.2)、`docs/REFERENCE_AUDIT.md`  
> **適用對象**：開發者、開源貢獻者，以及協作 AI（OpenClaw / Antigravity）

---

## 1. 架構總覽與模組依賴規則

W.A.S.A.T. 採用 **「模組化單體後端（Modular Monolith）＋ 內部事件匯流排（EventBus）＋ 純 SPA 前端 ＋ 反向 WebSocket 硬體閘道」** 架構。這能在保持單一專案好部署的同時，徹底杜絕跨模組循環依賴與義大利麵程式碼。

### 1.1 端到端資料流圖

```text
[Web Dashboard / Virtual Cubic]      [(P2A) Discord Bot]      [(P2B) HoloCubic HW]
       | HTTP REST / SSE / WS                | Bot API               | LAN WebSocket
=======v=====================================v=======================v=============
                          FastAPI Application (backend/app)
  +-----------------------------------------------------------------------------+
  |  API Routers (REST + SSE + /ws/cubic) — 僅負責驗證請求與序列化回傳             |
  +----------+-----------------------+-------------------------+----------------+
             |                       |                         |
             v                       v                         v
     +---------------+      +-----------------+      +-------------------+
     | agent/        |      | scheduler/      |      | finance/          |
     | - Loop & Tool |----->| - APScheduler   |      | - Firefly Adapter |---> Firefly III
     | - Persona     |----->| - Pomodoro      |      | - Draft & Confirm |     (REST API)
     | - Memory/FTS5 |      | - Timeline CRUD |      | - Multi-Currency  |
     +-------+-------+      +--------+--------+      +---------+---------+
             |                       |                         |
             v                       |                         |
     +---------------+               |                         |
     | llm/          |               +------------+------------+
     | - OpenAI SDK  |                            | Publish Domain Events
     | - (Opt)LiteLLM|                            v
     +---------------+            +-------------------------------+
                                  |  core/events.py (EventBus)    |
                                  +---------------+---------------+
                                                  | Subscribe
                                                  v
                                  +-------------------------------+
                                  |  cubic_gateway/               |
                                  |  - StateMachine (4 States)    |
                                  |  - WS Hub -> Virtual & Real   |
                                  +-------------------------------+
```

### 1.2 嚴格模組依賴矩陣（防循環引用）

| 模組 | 允許依賴的內部模組 | 嚴格禁止依賴 |
| :--- | :--- | :--- |
| `core/` | 無（最底層基礎設施） | 禁止 import 任何業務模組 |
| `llm/` | `core/` | `agent/`, `finance/`, `scheduler/`, `cubic_gateway/` |
| `finance/` | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `scheduler/` |
| `scheduler/` | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/` |
| `agent/` | `core/`, `llm/`, `finance/`（透過 Tool）, `scheduler/`（透過 Tool） | `cubic_gateway/`（通知一律透過 `EventBus` 發佈） |
| `cubic_gateway/` | `core/`（訂閱 `EventBus` 並推播狀態） | `agent/`, `llm/` |
| `channels/` (P2A) | `core/`, `agent/`, `scheduler/`, `finance/` | `cubic_gateway/` |

> **設計核心**：當 `finance` 確認並寫入一筆帳，它**不直接呼叫** `cubic_gateway`，而是向 `core/events.py` 發佈 `TransactionRecordedEvent`；由 `cubic_gateway` 監聽該事件後自動計算摘要並推送彈窗給所有連線中的終端（網頁虛擬模擬器與未來的實體 HoloCubic）。

---

## 2. 後端模組設計（`backend/`）

後端採用 **Python 3.11+（Conda 環境 `wasat` ＋ `requirements.txt`）＋ FastAPI ＋ Pydantic v2 ＋ SQLite（`aiosqlite` / SQLAlchemy 2.0 Async）**。

### 2.1 目錄與檔案職責

```text
backend/
├── requirements.txt            # 核心必裝套件（FastAPI, Pydantic, aiosqlite, APScheduler, httpx, openai, cryptography）
├── requirements-optional.txt   # 進階選配套件（litellm；Phase 2A 再增 discord.py, sqlite-vec）
├── requirements-dev.txt        # 開發測試套件（pytest, pytest-asyncio, respx, ruff）
├── tests/                      # pytest 單元與 API 測試（全數使用記憶體 SQLite 與 Mock Firefly）
└── app/
    ├── main.py                 # FastAPI 建立、Lifespan 啟動/關閉、掛載 Routers（< 80 行）
    ├── core/
    │   ├── config.py           # Pydantic BaseSettings（讀取 .env，全面使用 pathlib.Path）
    │   ├── database.py         # SQLite 連線管理、WAL 模式與 Schema/FTS5 初始化
    │   ├── security.py         # Fernet 對稱加密（資料庫內敏感 API Key 加解密與遮罩）
    │   ├── events.py           # 輕量級 Async EventBus（解耦各業務模組與終端推播）
    │   └── schemas.py          # 共用分頁、錯誤回應模型
    ├── llm/
    │   ├── base.py             # LLMClient 抽象介面與統一 Message/ToolCall 型別
    │   ├── openai_client.py    # 預設路徑：官方 openai AsyncOpenAI SDK
    │   ├── litellm_client.py   # 進階選配：延遲載入 litellm（未安裝時優雅報錯，不影響啟動）
    │   └── factory.py          # 依據設定建立並回傳對應 LLMClient 實例
    ├── finance/
    │   ├── client.py           # Firefly III REST API v1 非同步封裝（含帳戶/幣別/分類查詢與 422/503 分流）
    │   ├── schemas.py          # 交易、草稿確認、帳戶幣別選項與分類摘要 Pydantic 模型
    │   ├── service.py          # 兩階段記帳草稿(Draft→Confirm)、依幣別統計聚合、發佈事件
    │   └── router.py           # /api/v1/finance/*
    ├── scheduler/
    │   ├── engine.py           # APScheduler AsyncIOScheduler 封裝（由 FastAPI lifespan 單一啟停）
    │   ├── pomodoro.py         # 番茄鐘狀態管理（開始/暫停/重置，定期推播進度事件）
    │   ├── service.py          # 排程、待辦、提醒 CRUD 與日/週/月時間線聚合
    │   ├── schemas.py          # 排程與時間線模型（含 max_delay_hours 過期保護視窗）
    │   └── router.py           # /api/v1/scheduler/* 與 /api/v1/timeline/*
    ├── agent/
    │   ├── loop.py             # 受控對話迴圈（StepOutcome 明確退出判斷、max_steps=6 與 SSE 卡片推送）
    │   ├── tools.py            # 註冊表：get_finance_options, propose_transaction, confirm_transaction, cancel_transaction_draft, query_finance, create_schedule, list_schedules, start_pomodoro, search_memory
    │   ├── persona.py          # Markdown 人設分節管理與變數替換 ({{USER_NAME}}, {{BOT_NAME}})
    │   ├── memory.py           # L1 用戶畫像（遵循行動驗證原則、禁存易變狀態）+ FTS5 全文檢索；預留 L2 VectorRetriever
    │   ├── schemas.py          # 對話請求/回應與 SSE 串流事件格式
    │   └── router.py           # /api/v1/agent/*
    ├── cubic_gateway/
    │   ├── protocol.py         # WebSocket 封包 Pydantic 模型（後端統一以 Unicode 字元數強制截斷）
    │   ├── state_machine.py    # 四態切換引擎（IDLE / FINANCE_POPUP / POMODORO / AGENT_NOTIFY）
    │   ├── hub.py              # 多連線 WS Manager（同時支援 Virtual Cubic 與實體硬體）
    │   └── router.py           # /ws/cubic 與 /api/v1/cubic/*
    └── settings/
        ├── service.py          # 系統設定讀寫（LLM 設定、Firefly 連線測試、遮罩回傳）
        └── router.py           # /api/v1/settings/*
```

### 2.2 雙軌 LLM 抽象層（`llm/`）

為兼顧「開源新手開箱即用」與「進階玩家多模型管理」，所有上層邏輯一律只呼叫 `LLMClient`：

```python
class LLMClient(Protocol):
    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> LLMResponse: ...

    async def stream_chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[LLMChunk]: ...

    async def test_connection(self) -> tuple[bool, str]: ...
```

- **路徑 A（`provider_mode = "openai_compatible"`，預設）**：使用 `openai.AsyncOpenAI(base_url=..., api_key=...)`，原生支援 OpenAI、DeepSeek、Gemini OpenAI 相容端點、Ollama 與中轉站。
- **路徑 B（`provider_mode = "litellm"`，選配）**：獨立列於 `backend/requirements-optional.txt`（需要時執行 `pip install -r requirements-optional.txt` 安裝），程式內以延遲 `import litellm` 載入，未安裝時預設環境可零報錯啟動。

### 2.3 Firefly III 雙軌保護、多幣別與兩階段確認適配器（`finance/`）

- **零侵入原則**：僅呼叫 Firefly III 官方 `/api/v1/` 端點（使用 `Authorization: Bearer <PAT>` 與 `Accept: application/json`）：
  - `GET /api/v1/about`（連線測試與版本檢查）
  - `GET /api/v1/accounts?type=asset`（動態取得使用者所有扣款/資產帳戶與各自預設幣別）
  - `GET /api/v1/currencies`（動態取得已啟用幣別，如 `TWD`、`EUR`、`USD`）
  - `GET /api/v1/categories`（動態取得既有分類，降低 LLM 亂造分類名）
  - `POST /api/v1/transactions`（僅在二次確認或手動表單送出時寫入支出/收入）
  - `GET /api/v1/transactions?start=YYYY-MM-DD&end=YYYY-MM-DD&type=withdrawal`（查今日/本月明細）
  - `GET /api/v1/budgets` 與 `/api/v1/available-budgets`（查本月總預算與剩餘額度）
- **多幣別防呆統計**：
  - 嚴禁將不同幣別金額（例如 `280 TWD` 與 `4.5 EUR`）直接相加。
  - `GET /api/v1/finance/summary?range=today|month&currency=TWD` 支援指定幣別；未指定時取預設/首個啟用幣別，並在回應附上 `currency` 與 `available_currencies` 清單供前端切換檢視。
- **兩階段記帳確認（Human-in-the-Loop, HITL）**：
  - **原則**：透過 Agent 自然語言記帳時，**禁止第一輪直接寫入 Firefly III**。
  - **Step 1（建立待確認草稿）**：Agent 先呼叫 `get_finance_options` 確認實際帳戶與幣別，再呼叫 `propose_transaction` 在 SQLite `transaction_drafts` 建立一筆 `status="pending"` 的草稿並回傳結構化確認卡片（含 `draft_id`、金額、幣別、扣款帳戶、對象、分類、日期與可用帳戶/幣別清單），主動向使用者二次確認。
  - **Step 2（確認或修改後寫入）**：
    - 使用者可透過**對話回覆**（如「確認」或「改用 Revolut EUR 帳戶扣款」）讓 Agent 呼叫 `confirm_transaction(draft_id, overrides)`，**或**直接在 Web UI 確認卡片上修改下拉選單並點擊 **[確認入帳]**（直接打 `POST /api/v1/finance/drafts/{id}/confirm`，免再消耗 LLM Token）。
    - 確認入帳成功後才寫入 Firefly III、標記草稿為 `confirmed`，並發佈 `TransactionRecordedEvent` 觸發 Cubic 彈窗。
- **錯誤分流與降級容錯**：
  - 上游 Firefly 回傳 `422`（帳戶不存在、幣別未啟用、金額格式錯誤）→ 回傳明確 HTTP `422` 與詳細原因。
  - Firefly 未設定或連線逾時 → 回傳結構化 `FireflyUnavailableError`（HTTP `503`），**絕不導致 W.A.S.A.T. 主服務崩潰**。

---

## 3. SQLite 單一核心資料庫設計

所有 W.A.S.A.T. 自有資料集中儲存於單一 SQLite 檔案（預設 `data/wasat.db`），啟動時強制執行：
- `PRAGMA journal_mode=WAL;`（支援併發讀寫，徹底根治 Aggie `.json.lock` 與 Port 鎖死問題）
- `PRAGMA foreign_keys=ON;`
- `PRAGMA busy_timeout=5000;`

### 3.1 核心資料表（Phase 1）

| 資料表 | 用途 | 關鍵欄位 |
| :--- | :--- | :--- |
| `app_settings` | 系統與供應商設定 | `key` (PK), `value` (TEXT), `is_secret` (BOOL, 加密存放), `updated_at` |
| `personas` | 人設 Markdown 預設 | `id` (PK), `name`, `content_md`, `is_active` (BOOL), `updated_at` |
| `conversations` | 對話執行緒 | `id` (PK), `title`, `channel` (`web`/`discord`/`cubic`), `created_at`, `updated_at` |
| `messages` | 對話訊息與工具紀錄 | `id` (PK), `conversation_id` (FK), `role` (`user`/`assistant`/`tool`), `content`, `tool_calls_json`, `created_at` |
| `messages_fts` | **FTS5 全文檢索虛擬表** | 以 Trigger 與 `messages.content` 同步，提供預設零依賴關鍵字記憶回溯 |
| `user_profile_facts` | 長期用戶畫像（帶變更歷史） | `id` (PK), `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id`, `updated_at` |
| `schedule_items` | 排程、待辦、提醒與時間線事件 | `id` (PK), `kind` (`schedule`/`todo`/`reminder`), `title`, `description`, `category`, `start_at`, `end_at`, `status` (`pending`/`done`/`cancelled`), `remind_at`, `max_delay_hours` (INT, 預設 `2`), `notified_at`, `created_at` |
| `pomodoro_sessions` | 番茄鐘紀錄（同步寫入時間線） | `id` (PK), `task_title`, `duration_sec`, `elapsed_sec`, `status` (`running`/`paused`/`completed`/`aborted`), `started_at`, `ended_at` |
| `transaction_drafts` | **記帳待確認草稿（HITL）** | `id` (PK), `conversation_id` (NULLABLE), `title`, `amount`, `currency`, `tx_type`, `source_name`, `destination_name`, `category`, `tx_date`, `status` (`pending`/`confirmed`/`cancelled`), `firefly_tx_id`, `created_at`, `updated_at` |

> **Phase 2A 預留**：`memory_embeddings`（`sqlite-vec` 虛擬表）將在啟用選配向量外掛時按需建立，不影響 Phase 1 表結構。

---

## 4. API 與 WebSocket 契約規範（Contracts）

### 4.1 REST API 端點總覽（前綴 `/api/v1`）

| 模組 | 方法與路徑 | 功能說明 |
| :--- | :--- | :--- |
| **Health** | `GET /health` | 服務健康狀態、Firefly 連線狀態、已連線終端數量 |
| **Settings** | `GET /settings` / `PUT /settings` | 讀取（API Key 遮罩）與更新 LLM / Firefly / 使用者稱呼設定 |
| **Settings** | `POST /settings/test-llm` / `POST /settings/test-firefly` | 測試 LLM 與 Firefly III 連通性 |
| **Finance** | `GET /finance/options` | 取得 Firefly III 啟用中的資產帳戶（含各自幣別）、幣別與分類清單 |
| **Finance** | `GET /finance/summary?range=today\|month&currency=` | 依指定幣別取得今日花費、本月花費、剩餘預算、前 4 大分類與可用幣別列表 |
| **Finance** | `POST /finance/transactions` | 手動表單直接記帳（使用者已親手填完帳戶/幣別，寫入並觸發 `TransactionRecordedEvent`） |
| **Finance Drafts** | `GET /finance/drafts?status=pending` / `POST /finance/drafts` | 列出待確認草稿 / 建立待確認記帳草稿 |
| **Finance Drafts** | `POST /finance/drafts/{id}/confirm` / `POST /finance/drafts/{id}/cancel` | 確認草稿（支援帶入帳戶/幣別/金額覆寫）並寫入 Firefly III，或取消草稿 |
| **Agent** | `POST /agent/chat` | 與 Agent 對話（支援 SSE 串流、Tool 執行卡片與 `transaction_draft` 二次確認卡片） |
| **Agent** | `GET /agent/conversations` / `GET /agent/conversations/{id}` | 對話列表與歷史訊息 |
| **Agent** | `GET /agent/personas` / `PUT /agent/personas/{id}` | 人設列表、編輯與啟用 |
| **Agent** | `GET /agent/memory/profile` / `GET /agent/memory/search?q=` | 用戶畫像瀏覽與 FTS5 記憶檢索 |
| **Scheduler** | `GET/POST/PATCH/DELETE /scheduler/items` | 排程、待辦與提醒 CRUD |
| **Scheduler** | `GET /timeline?view=day\|week\|month&date=YYYY-MM-DD` | 日/週/月時間線事件列表、分類耗時佔比與趨勢統計 |
| **Pomodoro** | `POST /scheduler/pomodoro/start\|pause\|resume\|stop` / `GET /scheduler/pomodoro/current` | 控制與查詢目前番茄鐘狀態 |
| **Cubic** | `GET /cubic/status` / `POST /cubic/simulate` | 查看已連線終端（虛擬/實體）並支援手動觸發測試畫面 |

---

### 4.2 Cubic 終端 WebSocket 協議契約（`/ws/cubic`）

> **核心原則**：本協議由 **Phase 1 網頁虛擬模擬器（`VirtualCubic`）** 與 **Phase 2B 實體 HoloCubic（320×240, Lua + LVGL）** 100% 共用。
> **Unicode 截斷鐵律（Milestone 0 審計納入）**：所有字數上限皆以 **Unicode Code Points (`len(str)`)** 計算，並由後端 `cubic_gateway/protocol.py` 在推播前統一強制截斷（超長補 `…`），避免 Lua 原生 `#str` 按 UTF-8 Byte 切破中文字。

#### A. 客戶端連線握手（Client → Server）

```json
{
  "type": "hello",
  "client_type": "virtual_web",
  "device_id": "web-sim-01",
  "capabilities": ["display", "keys"]
}
```

*(實體硬體上線時 `client_type` 為 `"holocubic_hw"`)*

#### B. 伺服器狀態推播（Server → Client）

所有推播採用統一外殼，依 `state` 切換畫面：

```json
{
  "type": "state_update",
  "state": "IDLE | FINANCE_POPUP | POMODORO | AGENT_NOTIFY",
  "ttl_sec": 12,
  "timestamp": 1765369440,
  "payload": {}
}
```

- `ttl_sec`：`0` 表示持續顯示直到下一個事件；大於 `0`（例如 `12`）表示顯示 N 秒後由客戶端自動退回 `IDLE`。

**四種狀態的 `payload` 規格（硬上限保護）**：

1. **`IDLE`（待機狀態）**

```json
{
  "time_str": "20:24",
  "date_str": "12/10 THU",
  "mood": "sleepy",
  "next_event": "21:00 記帳回顧",
  "unread_count": 0
}
```

*(欄位限制：`mood` 列舉 `idle|sleepy|happy|focus|music`；`next_event` ≤ 24 字元)*

2. **`FINANCE_POPUP`（記帳完成彈窗，`ttl_sec = 12`）**

```json
{
  "last_tx": {
    "title": "晚餐拉麵",
    "amount": 280,
    "category": "餐飲",
    "currency": "TWD"
  },
  "today_spent": 430,
  "month_budget": 15000,
  "month_remaining": 9240,
  "top_categories": [
    { "name": "餐飲", "amount": 3200, "pct": 55, "color": "#F97316" },
    { "name": "交通", "amount": 1100, "pct": 19, "color": "#3B82F6" },
    { "name": "娛樂", "amount": 900, "pct": 16, "color": "#A855F7" },
    { "name": "其他", "amount": 560, "pct": 10, "color": "#64748B" }
  ]
}
```

*(硬上限保護：`top_categories` 最多 4 筆，其餘由後端合併為「其他」；`last_tx.title` ≤ 16 字元；`last_tx.category` 與 `top_categories[i].name` ≤ 8 字元。色碼維持 CSS Hex `"#RRGGBB"` 供 React 使用，Phase 2B Lua 端以 `tonumber(color:sub(2), 16)` 轉為 LVGL 整數色碼)*

3. **`POMODORO`（番茄鐘進行中，`ttl_sec = 0`）**

```json
{
  "task_title": "開發 W.A.S.A.T. 後端",
  "remaining_sec": 1140,
  "total_sec": 1500,
  "progress_pct": 24,
  "status": "running"
}
```

*(硬上限：`task_title` ≤ 20 字元)*

4. **`AGENT_NOTIFY`（提醒 / 對話摘要彈窗，`ttl_sec = 15`）**

```json
{
  "level": "reminder",
  "title": "每日記帳提醒",
  "message": "今天還沒記錄午餐和晚餐喔，要現在幫你記一筆嗎？",
  "avatar_mood": "happy"
}
```

*(硬上限：`title` ≤ 16 字元，`message` ≤ 60 字元)*

#### C. 客戶端按鍵與確認回傳（Client → Server）

```json
{
  "type": "key_event",
  "key": "LEFT | RIGHT | UP | DOWN | HOME",
  "action": "SHORT | LONG"
}
```

- **預設按鍵語意**：`LEFT`/`RIGHT` 手動切換檢視頁、`HOME`（短按）立即關閉彈窗回 `IDLE`、`UP`/`DOWN` 在番茄鐘頁控制暫停/繼續或在通知頁標記已讀。
- **實體長按防抖（Phase 2B）**：Lua 端僅在 `key.LONG_START` 發送一次 `"LONG"`，忽略每 200ms 重複觸發的 `key.LONG_REPEAT` 與 `key.LONG_END`。

#### D. 心跳機制

- Client 每 `30s` 發送 `{"type": "ping"}`，Server 回覆 `{"type": "pong", "timestamp": ...}`；斷線時 Client 採指數退避重連（1s → 2s → 5s → 最大 15s）。

---

## 5. 前端架構設計（`frontend/`）

前端採用 **Vite ＋ React 18+ ＋ TypeScript（嚴格模式）＋ Tailwind CSS ＋ shadcn/ui ＋ Recharts ＋ Zustand**，打包為純靜態 SPA。

### 5.1 目錄結構

```text
frontend/src/
├── main.tsx
├── App.tsx                     # 路由與全域版面（左側導覽列 + 主視窗 + 可收合 VirtualCubic 側欄）
├── api/
│   ├── client.ts               # 統一 fetch / 錯誤攔截 / BaseURL 封裝
│   ├── finance.ts              # 記帳、帳戶/幣別選項與草稿確認 API
│   ├── agent.ts                # 對話 SSE 串流、人設、記憶 API
│   ├── scheduler.ts            # 排程、時間線與番茄鐘 API
│   ├── settings.ts             # 設定與測試 API
│   └── cubicWs.ts              # /ws/cubic WebSocket Hook（含自動重連與心跳）
├── stores/
│   ├── useCubicStore.ts        # 虛擬終端即時狀態與倒數 TTL
│   └── useAppStore.ts          # 系統設定狀態與主題（深/淺色）
├── components/
│   ├── layout/                 # Sidebar, Topbar, StatusBadges
│   ├── charts/                 # 圓餅圖、日/週/月分佈柱狀圖（Recharts）
│   └── virtual-cubic/          # 68×46mm (aspect-[68/46]) 虛擬 HoloCubic 模擬器
│       ├── VirtualCubicFrame.tsx   # 外框 + 5 顆模擬實體鍵 (L/R/U/D/HOME)
│       ├── IdleView.tsx            # 待機時鐘與狀態圖示
│       ├── FinancePopupView.tsx    # 今日花費、剩餘預算、4 分類圓餅圖
│       ├── PomodoroView.tsx        # 任務與進度條
│       └── AgentNotifyView.tsx     # 提醒與對話氣泡
└── pages/
    ├── DashboardPage.tsx       # 總覽：多幣別切換卡片 + 快速記帳(含帳戶/幣別選單) + 今日行程 + VirtualCubic
    ├── AgentPage.tsx           # 對話視窗（含可編輯帳戶/幣別的二次確認卡片）、人設編輯與記憶面板
    ├── TimelinePage.tsx        # 日/週/月時間線視圖、分類統計圓餅圖與待辦清單
    └── SettingsPage.tsx        # LLM 雙軌設定、Firefly 連線設定與測試、終端狀態與測試按鈕
```

### 5.2 多語系（i18n）輕量策略（防 Token 浪費原則）

- **不自製 `scan_i18n.py` 掃描腳本**：避免重蹈舊式腳本維護成本高、消耗大量 AI Token 的覆轍。
- **前後端職責分離**：
  - **後端**：所有 API 欄位名、系統日誌與錯誤代碼（如 `FIREFLY_UNAVAILABLE`）維持純英文；使用者資料（記帳品項、排程、人設、對話）原生支援完整 UTF-8。
  - **前端**：Phase 1 衝刺期專注功能落地（先維持單一清晰 UI 語言，不重複維護多份翻譯檔）；待 Phase 2A 對外開源打磨時，再一次性導入 React 標準輕量 `react-i18next`（`locales/en.json` + `locales/zh-TW.json`）。

---

## 6. 基礎設施與部署架構（`infra/`）

### 6.1 兩種 Compose 檔案的明確分工

1. **`infra/docker-compose.dev.yml`（開發期專用）**：
   - 僅啟動隔離的 `wasat-firefly-dev`（對映本機 Port **`18080`**）與獨立資料庫 `wasat-firefly-dev-db`（Volume: `wasat_dev_firefly_db`）。
   - **完全不碰宿主機原本運行的 `firefly-iii` 容器與資料卷**。
   - 後端直接於 Conda 環境啟動熱重載：`conda activate wasat` → `uvicorn app.main:app --app-dir backend --reload --port 8000`；前端使用 `pnpm dev`。
2. **`infra/docker-compose.yml`（正式自用與開源發佈）**：
   - 預設啟動 `wasat-backend`（Port `8000`）與 `wasat-frontend`（Port `3000` / Nginx 反向代理 `/api` 與 `/ws` 至後端）。
   - 透過 `profiles: ["with-firefly"]` 選配啟動內建 Firefly III：
     - 已有 Firefly III 的用戶：執行 `docker compose up -d`，於 `.env` 設 `FIREFLY_BASE_URL=http://host.docker.internal:<PORT>`。
     - 全新開源用戶：執行 `docker compose --profile with-firefly up -d` 一鍵啟動全套。

### 6.2 跨平台路徑與環境變數規範

- 所有檔案路徑在 Python 中一律使用 `pathlib.Path`，嚴禁硬編碼反斜線 `\` 或磁碟機代號（如 `C:\`）。
- 敏感設定僅存於 `.env`（不入 Git）或透過 `core/security.py` 加密後存於 SQLite；`GET /api/v1/settings` 回傳金鑰時一律遮罩為 `sk-****1234`。