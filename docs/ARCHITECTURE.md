# W.A.S.A.T. 系統架構設計書（Architecture Specification）

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **版本**：v2.2（完整無刪減版：保留 v2.1 全部規格與 JSON 契約，補齊 M10 / M10.1 落地細節與 Agent 排程自動觸發 Google 推送修復，並詳定第 7.3 節 Milestone 11A「週目標習慣 ＋ 可選日記模組（內嵌於 AgentPage）＋ 月度自動總結報表（內嵌於 TimelinePage，含開機自動補跑）＋ 可隱藏教學提示」完整契約）  
> **基準文件**：`docs/PROJECT_BLUEPRINT.md` (v1.3)、`docs/REFERENCE_AUDIT.md`、`docs/PHASE2A_ROADMAP.md`  
> **適用對象**：開發者、開源貢獻者，以及協作 AI（OpenClaw / Antigravity）

---

## 1. 架構總覽與模組依賴規則

W.A.S.A.T. 採用 **「模組化單體後端（Modular Monolith）＋ 內部事件匯流排（EventBus）＋ 純 SPA 前端 ＋ 反向 WebSocket 硬體閘道」** 架構。這能在保持單一專案好部署的同時，徹底杜絕跨模組循環依賴與義大利麵程式碼。

### 1.1 端到端資料流圖

```text
[Web Dashboard / Virtual Cubic]    [(P2A) Discord Bot]    [(P2A) Google Cal/Tasks]    [(P2B) HoloCubic HW]
       | HTTP REST / SSE / WS            | Bot API               ^ HTTPS REST (OAuth)        | LAN WebSocket
=======v=================================v=======================|===========================v=============
                          FastAPI Application (backend/app)
  +---------------------------------------------------------------------------------------------------+
  |  API Routers (REST + SSE + /ws/cubic) — 僅負責驗證請求與序列化回傳                                   |
  +----------+-----------------------+-------------------------+--------------------------------------+
             |                       |                         |
             v                       v                         v
     +---------------+      +-----------------+      +-------------------+
     | agent/        |      | scheduler/      |      | finance/          |
     | - Loop & Tool |----->| - APScheduler   |      | - Firefly Adapter |---> Firefly III
     | - Persona     |----->| - Pomodoro Tick |      | - Draft & Confirm |     (REST API)
     | - Memory/FTS5 |      | - Timeline CRUD |      | - Tags / Transfer |
     | - Diary Tools |----->| diary/ & habits/|      +---------+---------+
     +-------+-------+      +--------+--------+                |
             |                       |                         |
             v                       |                         |
     +---------------+               |                         |
     | llm/          |               +------------+------------+
     | - OpenAI SDK  |                            | Publish Domain Events
     | - (Opt)LiteLLM|                            v
     | - /models API |            +-----------------------------------------------+
     +---------------+            |          core/events.py (EventBus)            |
                                  +-------+---------------+---------------+-------+
                                          |               |               |
                                          v               v               v
                                  +--------------+ +-------------+ +---------------------+
                                  | cubic_gateway| | proactive/  | | integrations/google |
                                  | - 4-State Hub| | reports/    | | - Calendar Events   |
                                  |              | | discord/    | | - Tasks (Todo/Habit)|
                                  +--------------+ +-------------+ +---------------------+
```

### 1.2 嚴格模組依賴矩陣（防循環引用）

| 模組 | 允許依賴的內部模組 | 嚴格禁止依賴 |
| :--- | :--- | :--- |
| `core/` | 無（最底層基礎設施） | 禁止 import 任何業務模組 |
| `llm/` | `core/` | `agent/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `finance/` | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `scheduler/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `scheduler/` | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `habits/` (P2A) | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `llm/`, `finance/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `diary/` (P2A) | `core/` | `agent/`, `cubic_gateway/`, `llm/`, `finance/`, `scheduler/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `reports/` |
| `agent/` | `core/`, `llm/`, `finance/`（透過 Tool）, `scheduler/`（透過 Tool）, `habits/`（透過 Tool）, `diary/`（透過 Tool） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`（通知與外部同步一律透過 `EventBus` 發佈） |
| `proactive/` (P2A) | `core/`（訂閱 `ReminderTriggeredEvent`）, `llm/`, `agent/`（讀取人設、畫像與寫入主對話串）, `scheduler/`, `habits/`, `finance/`（唯讀）, `diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`（一律透過 `EventBus` 推播） |
| `reports/` (P2A) | `core/`（發佈 `ProactiveMessageEvent`）, `llm/`, `agent/`（讀取人設與畫像）, `finance/`（唯讀）, `scheduler/`（唯讀）, `habits/`（唯讀）, `diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/` |
| `cubic_gateway/` | `core/`（訂閱 `EventBus` 並推播狀態） | `agent/`, `llm/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `integrations/` (P2A) | `core/`（訂閱 `EventBus`）, `scheduler/`, `habits/`（唯讀帶截止日習慣） | `agent/`, `llm/`, `cubic_gateway/`, `channels/`, `proactive/`, `diary/`, `reports/` |
| `channels/` (P2A) | `core/`（訂閱 `EventBus`）, `agent/`, `scheduler/`, `finance/`, `habits/` | `cubic_gateway/`, `proactive/`, `integrations/`, `reports/` |

> **設計核心**：當 `agent/` 建立排程或習慣時，**必須呼叫 `scheduler/service.py` 與 `habits/service.py`**（嚴禁繞過 Service 直接寫入 SQLite），確保 `ScheduleChangedEvent` / `HabitChangedEvent` 必定透過 `core/events.py` 發佈，由 `integrations/google` 自動接手完成推送；當 `reports/` 完成月報生成時，透過 `EventBus` 發佈事件自動同步至 Web、HoloCubic 與 Discord。

---

## 2. 後端模組設計（`backend/`）

後端採用 **Python 3.11+（Conda 環境 `wasat` ＋ `requirements.txt`）＋ FastAPI ＋ Pydantic v2 ＋ SQLite（`aiosqlite` / SQLAlchemy 2.0 Async）**。

### 2.1 目錄與檔案職責

```text
backend/
├── requirements.txt            # 核心必裝套件（FastAPI, Pydantic, aiosqlite, APScheduler, httpx, openai, cryptography, pyyaml, discord.py）
├── requirements-optional.txt   # 重型選配套件（litellm；M11B 再啟用 sqlite-vec）
├── requirements-dev.txt        # 開發測試套件（pytest, pytest-asyncio, respx, ruff）
├── tests/                      # pytest 單元與 API 測試（全數使用記憶體 SQLite 與 Mock Firefly / Discord / Google）
└── app/
    ├── main.py                 # 極簡 FastAPI 進入點（< 80 行紅線）
    ├── api_router.py           # 集中掛載所有模組 Routers
    ├── core/
    │   ├── lifespan.py         # FastAPI Lifespan 啟停管理（DB / Scheduler / Proactive / MonthlyReport Catch-up / CubicHub / Discord / GoogleSync）
    │   ├── config.py           # Pydantic BaseSettings（讀取 .env，全面使用 pathlib.Path）
    │   ├── database.py         # SQLite 連線管理、WAL 模式與 Schema/FTS5 初始化（含 external_sync_links, diary_entries, monthly_reports）
    │   ├── security.py         # Fernet 對稱加密（資料庫內敏感 API Key / Bot Token / OAuth Token 加解密與遮罩）
    │   ├── events.py           # 輕量級 Async EventBus（解耦各業務模組、終端推播與外部同步）
    │   └── schemas.py          # 共用分頁、錯誤回應模型
    ├── llm/
    │   ├── base.py             # LLMClient 抽象介面與統一 Message/ToolCall 型別
    │   ├── openai_client.py    # 預設路徑：官方 openai AsyncOpenAI SDK（支援本機 Ollama / LiteLLM Proxy 免 Key）
    │   ├── litellm_client.py   # 進階選配：延遲載入 litellm（未安裝時優雅報錯，不影響啟動）
    │   ├── discovery.py        # 呼叫 GET {base_url}/models 探測模型清單，並解析 LiteLLM config.yaml
    │   └── factory.py          # 依據設定、啟用中供應商或指定 worker_provider_id 建立 LLMClient 實例
    ├── finance/
    │   ├── client.py           # Firefly III REST API v1 非同步封裝（分頁分類/標籤查詢、轉帳、刪除、Cash Account 預設與 422/503 分流）
    │   ├── schemas.py          # 交易、草稿確認（含 tags 與 validation_warnings）、帳戶幣別選項與分類摘要模型
    │   ├── drafts.py           # 兩階段記帳草稿 CRUD（含 conversation_id 隔離與帳戶原生幣別自動繼承）、白名單校驗與取消
    │   ├── transactions.py     # 近期交易查詢（30 天上限、過濾初始餘額）與一鍵刪除錯帳服務
    │   ├── service.py          # 記帳寫入（支出/收入/轉帳）、依幣別統計聚合、發佈事件
    │   └── router.py           # /api/v1/finance/*
    ├── scheduler/
    │   ├── engine.py           # APScheduler AsyncIOScheduler 封裝（由 FastAPI lifespan 單一啟停，統一 UTC 比對，觸發 ReminderTriggeredEvent）
    │   ├── pomodoro.py         # 番茄鐘狀態機 + 背景 1 秒非同步 Tick 迴圈，即時透過 EventBus 推播進度
    │   ├── service.py          # 排程、待辦、提醒 CRUD（統一發佈 ScheduleChangedEvent / ScheduleDeletedEvent，附唯讀 synced_providers）與時間線聚合
    │   ├── schemas.py          # 排程與時間線模型（含 max_delay_hours 過期保護視窗）
    │   └── router.py           # /api/v1/scheduler/* 與 /api/v1/timeline/*
    ├── habits/                 # (Phase 2A — M7 / M9.1 / M11A 升級) 每日與每週彈性習慣追蹤
    │   ├── schemas.py          # 習慣（含 frequency_type, target_per_week, end_date）、打卡紀錄、Streak 與熱力圖格點模型
    │   ├── streaks.py          # 每日連續天數與每週（ISO 週）連續週數純計算邏輯
    │   ├── service.py          # 習慣 CRUD（統一發佈 HabitChangedEvent / HabitDeletedEvent）、依時區打卡/撤銷
    │   ├── heatmap.py          # 365 天 0..4 五階強度熱力圖聚合
    │   └── router.py           # /api/v1/habits/*
    ├── diary/                  # (Phase 2A — M11A 新增，可選模組) 輕量個人日記與 FTS5 檢索
    │   ├── schemas.py          # 日記建立/更新/列表/搜尋模型（含 mood 列舉與 tags）
    │   ├── service.py          # 日記 CRUD、FTS5/LIKE 關鍵字檢索與當月心情分佈統計
    │   └── router.py           # /api/v1/diary/*
    ├── reports/                # (Phase 2A — M11A 新增) 月度自動總結報表引擎
    │   ├── schemas.py          # 月報結構化指標（多幣別隔離財務、時間線/番茄鐘、每日/週習慣、日記心情）與報表回應模型
    │   ├── aggregator.py       # 跨模組唯讀資料聚合（Firefly 依幣別分組、時間線、習慣達標率正規化平均、日記統計）
    │   ├── service.py          # 呼叫背景 Worker LLM 套用人設生成月度總結、持久化至 monthly_reports 與 EventBus 推播
    │   ├── scheduler.py        # 每月 1 號 09:00（使用者時區）排程 ＋ Docker 晚開啟動補跑檢查（冪等防重複）
    │   └── router.py           # /api/v1/reports/*
    ├── proactive/              # (Phase 2A — M8 / M10) 人設對話式主動陪伴、定期回顧與排程提醒人設化
    │   ├── schemas.py          # 陪伴規則（支援 interval/daily/weekly/monthly/cron）、免打擾與 Worker 設定模型
    │   ├── prompt_builder.py   # 生活上下文組裝器（人設、L1、時區、每日/週習慣分組、排程、Firefly 摘要與提醒包裝）
    │   ├── reminders.py        # 訂閱 ReminderTriggeredEvent 轉人設對話寫入主對話串並發佈 ProactiveMessageEvent
    │   ├── service.py          # 規則 CRUD、跨午夜免打擾、Worker LLM 生成寫入主對話串
    │   ├── scheduler.py        # 將啟用中的 proactive_rules 同步註冊至 APScheduler
    │   └── router.py           # /api/v1/proactive/*
    ├── channels/               # (Phase 2A — M9 / M9.1) 外部隨身通訊通道
    │   └── discord/
    │       ├── schemas.py      # Discord 設定、執行狀態與測試推播 Pydantic 模型
    │       ├── config.py       # 讀寫加密 Bot Token、Allowlist User ID、推播/對話頻道與啟用開關
    │       ├── views.py        # Embed 建構器與 HITL 互動按鈕（警告前置鎖定），延遲匯入 discord
    │       ├── commands.py     # 6 顆零 Token Slash Commands (/help, /summary, /habit, /today, /pomo, /new) 與白名單守衛
    │       ├── manager.py      # 非同步 Bot 生命週期管理器（多筆草稿發送、訂閱 ProactiveMessageEvent）
    │       └── router.py       # /api/v1/channels/discord/*
    ├── integrations/           # (Phase 2A — M10) 外部日曆與任務整合層（純 httpx 非同步，免裝肥大 SDK）
    │   └── google/
    │       ├── schemas.py      # Google 設定、連線狀態與同步結果 Pydantic 模型
    │       ├── oauth_base.py   # OAuth 基礎配置與遮罩防覆寫保護
    │       ├── oauth.py        # OAuth 2.0 授權網址、CSRF state 校驗、Callback 換 Token、Fernet 加密
    │       ├── token_refresh.py# Access Token 到期前 60 秒自動 Refresh
    │       ├── calendar_client.py # Google Calendar API v3 非同步封裝（schedule -> Event，帶完整 IANA 時區）
    │       ├── tasks_client.py # Google Tasks API v1 非同步封裝（todo/reminder 及帶 end_date 習慣 -> Task）
    │       ├── sync_handlers.py# 獨立短連線 EventBus 處理器
    │       ├── sync_service.py # 單向推送邏輯與手動全量補推
    │       └── router.py       # /api/v1/integrations/google/*（OAuth Callback 採 302 Redirect 回前端，零 HTML）
    ├── agent/
    │   ├── loop.py             # 受控對話迴圈（支援單輪多筆草稿收集、StepOutcome 退出判斷、max_steps=6 與 SSE 卡片推送）
    │   ├── conversations.py    # 歷史會話封存/隱藏、改名與刪除（100% 保護 L1 記憶）
    │   ├── tool_definitions.py # 工具 Schema 定義（含選填 currency、tags、週目標 create_habit、write_diary/search_diary、L1 刪除）
    │   ├── tools.py            # 工具執行派發註冊表（建立排程必走 scheduler/service.py 確保觸發 EventBus）
    │   ├── profile_tools.py    # L1 長期用戶偏好寫入（save_user_preference）與精準刪除（delete_user_preference）
    │   ├── habit_tools.py      # list_habits、create_habit（含 frequency_type, target_per_week, end_date）與 log_habit 工具實作
    │   ├── diary_tools.py      # (M11A 新增) write_diary 與 search_diary 工具實作（依 feature_diary_enabled 生效）
    │   ├── persona.py          # Markdown 人設完整 CRUD、語言自適應、初次對話提示與 Firefly 上下文注入
    │   ├── memory.py           # L1 用戶畫像 CRUD（含 PATCH/DELETE 防汙染）+ FTS5/LIKE 全文檢索；預留 L2 VectorRetriever (M11B)
    │   ├── schemas.py          # 對話請求/回應與 SSE 串流事件格式
    │   └── router.py           # /api/v1/agent/*
    ├── cubic_gateway/
    │   ├── protocol.py         # WebSocket 封包 Pydantic 模型（後端統一以 Unicode 字元數強制截斷）
    │   ├── state_machine.py    # 四態切換引擎（IDLE / FINANCE_POPUP / POMODORO / AGENT_NOTIFY）
    │   ├── hub.py              # 多連線 WS Manager + 背景週期性 IDLE 時鐘與下一日程刷新任務
    │   └── router.py           # /ws/cubic 與 /api/v1/cubic/*
    └── settings/
        ├── providers.py        # 命名 LLM 供應商設定檔 CRUD、切換啟用中供應商與 LiteLLM YAML 匯入
        ├── service.py          # 系統設定讀寫（LLM 設定、功能模組開關含 feature_diary_enabled、時區、Firefly 連線測試）
        └── router.py           # /api/v1/settings/*
```

### 2.2 雙軌 LLM 抽象層、命名供應商與選配 Worker 路由（`llm/` + `settings/providers.py`）

為兼顧「開源新手開箱即用」、「本機模型（Ollama / LiteLLM Proxy）零摩擦接入」與「進階玩家多模型與背景成本控制」，所有上層邏輯一律只呼叫 `LLMClient`：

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

- **路徑 A（`provider_mode = "openai_compatible"`，預設）**：使用 `openai.AsyncOpenAI(base_url=..., api_key=...)`，原生支援 OpenAI、DeepSeek、Gemini OpenAI 相容端點、**本機 Ollama（`http://localhost:11434/v1`）**與 **本機 LiteLLM Proxy（如 `http://127.0.0.1:8989/v1`）**。
- **路徑 B（`provider_mode = "litellm"`，選配）**：獨立列於 `backend/requirements-optional.txt`（需要時執行 `pip install -r requirements-optional.txt` 安裝），程式內以延遲 `import litellm` 載入，未安裝時預設環境可零報錯啟動；適用於直接在 Python 內呼叫原生 Claude / AWS Bedrock / Vertex AI 等非 OpenAI 相容協議。
- **本機端點免金鑰放行**：當 `base_url` 指向 `localhost`、`127.0.0.1`、`::1` 或 `host.docker.internal` 時，若 `api_key` 為空，後端自動填入佔位字串（如 `"local-no-key"`），**嚴禁誤報 `LLM API key is not configured`**。
- **表單即時探測（Inline Probe）**：`POST /api/v1/settings/test-llm` 與 `POST /api/v1/settings/providers/fetch-models` 皆接受請求 body 直接傳入當下表單值（傳入遮罩值或省略才回退讀取 SQLite）。
- **命名供應商與模型探測**：支援命名多供應商切換、`GET {base_url}/models` 探測與 LiteLLM `config.yaml` 安全匯入。
- **選配背景 Worker 路由**：`llm/factory.py` 提供 `get_llm_client_for_provider(provider_id: int | None)`；當 `proactive`（定時陪伴、到點提醒人設化）或 **`reports`（月度總結敘事生成）** 執行背景任務時，優先使用 `app_settings["worker_provider_id"]` 指定之輕量／本機供應商（未設定或已刪除則平滑回退主供應商）。

### 2.3 Firefly III 雙軌保護、多幣別、標籤與兩階段確認適配器（`finance/`）

- **零侵入原則與 80/20 邊界**：僅呼叫 Firefly III 官方 `/api/v1/` 端點（使用 `Authorization: Bearer <PAT>` 與 `Accept: application/json`）。**嚴禁由 Agent 自動建立 Firefly 帳戶或幣別**，重度設定留給 Firefly 原生網頁並由 Dashboard 提供快捷深連結：
  - `GET /api/v1/about`、`GET /api/v1/accounts?type=asset`、`GET /api/v1/currencies`
  - `GET /api/v1/categories`（分頁完整拉取）、`GET /api/v1/tags`（分頁完整拉取；無標籤回傳 `[]`）
  - `POST /api/v1/transactions`（支援 `withdrawal`、`deposit`、`transfer` 與選配 `tags`；`withdrawal` 留空 `destination_name` 時省略該鍵交由 Firefly 套用 `Cash account`）
  - `GET /api/v1/transactions?start=YYYY-MM-DD&end=YYYY-MM-DD&type=...`（近期日常清單上限 `today + 30 days` 並過濾 `opening balance`）
  - `DELETE /api/v1/transactions/{id}`、`GET /api/v1/budgets`、`/api/v1/available-budgets`
- **多幣別防呆統計、帳戶原生幣別繼承與兩階段確認（HITL）**：
  - 嚴禁跨幣別混加（含月度報表 `reports/aggregator.py` 一樣嚴格依幣別分組計算收支與上月增減）。
  - Agent 呼叫 `propose_transaction` 未指定幣別時，後端自動繼承所選資產帳戶之 `currency_code`；支援單輪多筆草稿與 `conversation_id` 隔離。
  - 上游 Firefly `422` 與 `503` 明確分流；Firefly 離線時絕不阻斷主服務或月報生成。

### 2.4 Agent 語言自適應、人設 CRUD 與 L1 長期偏好防汙染管理

- **語言自適應**：預設人設明確指示跟隨使用者輸入語言回覆。
- **人設完整生命週期**：維持單一預設人設（`W.A.S.A.T. Default Butler`），提供新增／編輯／切換／刪除（禁止刪最後一筆），並於首度對話結尾溫和提醒可自訂人設。
- **L1 偏好管理**：提供 `save_user_preference` 與 `delete_user_preference` 雙工具，及前端「L1 畫像」面板行內編輯（`PATCH`）與刪除（`DELETE`）。

---

## 3. SQLite 單一核心資料庫設計

所有 W.A.S.A.T. 自有資料集中儲存於單一 SQLite 檔案（預設 `data/wasat.db`），啟動時強制執行：
- `PRAGMA journal_mode=WAL;`
- `PRAGMA foreign_keys=ON;`
- `PRAGMA busy_timeout=5000;`

### 3.1 核心資料表（Phase 1 + M7–M11A）

| 資料表 | 用途 | 關鍵欄位 |
| :--- | :--- | :--- |
| `app_settings` | 系統與全域設定（含功能模組開關：`feature_habits_enabled`、`feature_proactive_enabled`、`feature_reviews_enabled`、**`feature_diary_enabled`**；主動陪伴與 Worker 設定；Discord 設定；Google OAuth 設定） | `key` (PK), `value` (TEXT), `is_secret` (BOOL, 加密存放), `updated_at` |
| `llm_providers` | 命名 LLM 供應商設定檔 | `id` (PK), `name` (UNIQUE), `provider_mode`, `base_url`, `api_key_encrypted`, `default_model`, `cached_models_json`, `is_active`, `created_at`, `updated_at` |
| `personas` | 人設 Markdown（支援完整 CRUD） | `id` (PK), `name`, `content_md`, `is_active`, `updated_at` |
| `conversations` | 對話執行緒 | `id` (PK), `title`, `channel` (`web`/`discord`/`cubic`), `is_archived` (INT DEFAULT 0), `created_at`, `updated_at` |
| `messages` | 對話訊息與工具紀錄 | `id` (PK), `conversation_id` (FK), `role`, `content`, `tool_calls_json`, `created_at` |
| `messages_fts` | **FTS5 全文檢索虛擬表** | 以 Trigger 與 `messages.content` 同步（`trigram` tokenizer；1–2 字 CJK 自動降級 `LIKE`） |
| `user_profile_facts` | 長期用戶畫像（帶變更歷史，支援行內編輯與刪除） | `id` (PK), `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id` (NULLABLE), `updated_at` |
| `schedule_items` | 排程、待辦、提醒與時間線事件 | `id` (PK), `kind` (`schedule`/`todo`/`reminder`), `title`, `description`, `category`, `start_at`, `end_at`, `status`, `remind_at`, `max_delay_hours`, `notified_at`, `created_at` |
| `pomodoro_sessions` | 番茄鐘紀錄（同步寫入時間線） | `id` (PK), `task_title`, `duration_sec`, `elapsed_sec`, `status`, `started_at`, `ended_at` |
| `transaction_drafts` | 記帳待確認草稿（HITL，Web 與 Discord 共用） | `id` (PK), `conversation_id` (NULLABLE), `title`, `amount`, `currency`, `tx_type`, `source_name`, `destination_name`, `category`, `tags_json`, `tx_date`, `status`, `firefly_tx_id`, `created_at`, `updated_at` |
| `habits` | 習慣追蹤定義（M7 / M9.1 / **M11A 支援每週彈性目標**） | `id` (PK), `name` (UNIQUE), `icon`, `color`, `unit`, `target_per_day` (INT DEFAULT 1), **`frequency_type` (`daily`\|`weekly`, DEFAULT `'daily'`)**, **`target_per_week` (INT NULL)**, `end_date` (`YYYY-MM-DD` NULL), `archived` (INT DEFAULT 0), `created_at` |
| `habit_logs` | 每日習慣打卡紀錄（M7） | `id` (PK), `habit_id` (FK → `habits.id` ON DELETE CASCADE), `log_date` (`YYYY-MM-DD`, 當地時區), `count`, `note`, `created_at` |
| `proactive_rules` | 人設主動陪伴與定期回顧規則（M8） | `id` (PK), `name`, `rule_type`, `trigger_type`, `interval_minutes`, `time_of_day`, `day_of_week`, `day_of_month`, `cron_expr`, `prompt_hint`, `enabled`, `last_triggered_at`, `created_at`, `updated_at` |
| `external_sync_links` | 外部日曆與任務映射表（M10 / M12 複用） | `id` (PK), `entity_type` (`schedule_item`/`habit`), `local_item_id`, `provider` (`google_calendar`/`google_tasks`), `external_id`, `external_etag`, `last_synced_at`, `UNIQUE(entity_type, local_item_id, provider)` |
| `diary_entries` | **可選輕量日記表（M11A 新增）** | `id` (PK), `entry_date` (`YYYY-MM-DD`, 當地時區), `title` (TEXT DEFAULT `''`), `mood` (`happy`/`calm`/`tired`/`anxious`/`excited`/`neutral`, DEFAULT `'neutral'`), `content` (TEXT), `tags_json` (TEXT DEFAULT `'[]'`), `source` (`web`/`discord`/`agent`, DEFAULT `'web'`), `created_at`, `updated_at` |
| `diary_fts` | **日記 FTS5 全文檢索虛擬表（M11A 新增）** | 以 Trigger 與 `diary_entries(title, content)` 同步（`trigram` tokenizer；1–2 字 CJK 自動降級 `LIKE`） |
| `monthly_reports` | **月度自動總結報表快照（M11A 新增）** | `id` (PK), `report_month` (`YYYY-MM`, UNIQUE), `metrics_json` (TEXT), `summary_md` (TEXT), `generated_at` (TEXT), `pushed_at` (TEXT NULL) |

> **後續 Phase 2A 預留表（M11B）**：`memory_embeddings`（`sqlite-vec` 選配語意記憶表）。

---

## 4. API 與 WebSocket 契約規範（Contracts）

### 4.1 REST API 端點總覽（前綴 `/api/v1`）

| 模組 | 方法與路徑 | 功能說明 |
| :--- | :--- | :--- |
| **Health** | `GET /health` | 服務健康狀態、`env`（`development`/`production`）、脫敏 `firefly_target`、Firefly 連線狀態、已連線終端數量 |
| **Settings** | `GET /settings` / `PUT /settings` | 讀取（API Key 遮罩）與更新 LLM / Firefly / 時區 / 使用者稱呼 / 功能模組開關（含 `feature_diary_enabled`） |
| **Settings** | `POST /settings/test-llm` / `POST /settings/test-firefly` | 測試連通性（`test-llm` 支援直接帶入未儲存表單欄位與本機免 Key） |
| **LLM Providers** | `GET /settings/providers` / `POST /settings/providers`<br>`PUT /settings/providers/{id}` / `DELETE /settings/providers/{id}`<br>`POST /settings/providers/{id}/activate` | 命名供應商設定檔 CRUD、金鑰加密遮罩，以及一鍵切換啟用中供應商 |
| **Model Discovery** | `POST /settings/providers/fetch-models` | 呼叫 `GET {base_url}/models` 解析 OpenAI 相容 JSON 模型清單 |
| **LiteLLM Import** | `POST /settings/providers/import-litellm-yaml` | 安全解析 LiteLLM `config.yaml` 並建立/更新命名供應商 |
| **Finance** | `GET /finance/options` · `GET /finance/summary?range=today\|month&currency=`<br>`POST /finance/transactions` · `GET /finance/transactions/recent?limit=10` · `DELETE /finance/transactions/{tx_id}` | 帳戶/幣別/分類/標籤選項、依幣別摘要、手動記帳、近期交易查詢與一鍵刪帳 |
| **Finance Drafts** | `GET /finance/drafts?status=pending&conversation_id=` · `POST /finance/drafts`<br>`POST /finance/drafts/{id}/confirm` · `POST /finance/drafts/{id}/cancel` | 指定會話待確認草稿、建立草稿（含幣別繼承與 `tags`）、確認覆寫寫入 Firefly 或取消 |
| **Agent** | `POST /agent/chat`<br>`GET /agent/conversations?include_archived=false` · `GET/PATCH/DELETE /agent/conversations/{id}`<br>`GET/POST /agent/personas` · `PUT/DELETE /agent/personas/{id}`<br>`GET /agent/memory/profile` · `PATCH/DELETE /agent/memory/profile/{id}` · `GET /agent/memory/search?q=` | SSE 對話串流（單輪多草稿）、會話管理、人設 CRUD、L1 畫像編輯刪除與 FTS5/LIKE 檢索 |
| **Scheduler** | `GET/POST/PATCH/DELETE /scheduler/items`<br>`GET /timeline?view=day\|week\|month&date=YYYY-MM-DD`<br>`POST /scheduler/pomodoro/start\|pause\|resume\|stop` · `GET /scheduler/pomodoro/current` | 排程/待辦/提醒 CRUD（附唯讀 `synced_providers`，異動統一發佈事件）、時間線聚合與番茄鐘控制 |
| **Habits (M7/9.1/11A)** | `GET/POST /habits` · `PATCH/DELETE /habits/{id}`<br>`POST /habits/{id}/log` · `DELETE /habits/logs/{log_id}`<br>`GET /habits/heatmap?days=365&habit_id=` | 支援 `daily` 與 `weekly` 彈性目標及 `end_date`；回傳 `week_count`、`streak_unit`（`day`/`week`）與 365 天熱力圖 |
| **Diary (M11A)** | `GET /diary?month=YYYY-MM&q=&mood=` · `POST /diary`<br>`GET/PATCH/DELETE /diary/{id}` | 日記月份列表、關鍵字/心情篩選與完整 CRUD（`feature_diary_enabled` 關閉時僅隱藏入口不刪資料） |
| **Reports (M11A)** | `GET /reports/monthly` · `GET /reports/monthly/{month}`<br>`POST /reports/monthly/{month}/generate` | 列出已產生月報清單、查詢指定月份（`YYYY-MM`）報表、即時手動產生或重算月報（可選 `push=false`） |
| **Proactive (M8)** | `GET/PUT /proactive/config`<br>`GET/POST /proactive/rules` · `PATCH/DELETE /proactive/rules/{id}`<br>`POST /proactive/rules/{id}/trigger` | 主動陪伴全域設定、日/週/月陪伴與回顧規則 CRUD 與試跑端點 |
| **Discord (M9/9.1)** | `GET /channels/discord/status` · `PUT /channels/discord/config`<br>`POST /channels/discord/start` · `POST /channels/discord/stop` · `POST /channels/discord/test-notify` | Discord Bot 執行狀態、加密設定、免重啟即時開關與測試推播 |
| **Google Sync (M10)** | `GET /integrations/google/status` · `PUT /integrations/google/config`<br>`GET /integrations/google/auth-url?redirect_uri=` · `GET /integrations/google/callback`<br>`POST /integrations/google/disconnect` · `POST /integrations/google/sync-now` | Google OAuth 2.0 授權、中斷連結、同步開關設定與手動單向全量推送 |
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

4. **`AGENT_NOTIFY`（提醒 / 主動陪伴 / 月報通知彈窗，`ttl_sec = 15`）**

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

#### E. 即時同步防呆規範

1. **IDLE 時鐘與下一日程自動刷新**：後端 `cubic_gateway/hub.py` 每 10 秒檢查變動並廣播，前端 `IdleView.tsx` 補上本地每秒刷新備援。
2. **番茄鐘 1 秒即時倒數同步**：後端 `scheduler/pomodoro.py` 每 1 秒透過 `EventBus` 發佈 `PomodoroUpdatedEvent` 同步至 Cubic 與 `TimelinePage`。
3. **前端全域持久 WebSocket 連線**：掛載於最頂層 `App.tsx`。

---

## 5. 前端架構設計（`frontend/`）

前端採用 **Vite ＋ React 18+ ＋ TypeScript（嚴格模式）＋ Tailwind CSS ＋ Recharts ＋ Zustand ＋ lucide-react**，打包為純靜態 SPA。**頂部導覽列維持精簡 5 格**（`Dashboard` / `Agent` / `Timeline` / `Habits` / `Settings`），日記內嵌於 `AgentPage` 切換、月報內嵌於 `TimelinePage` 子分頁。

### 5.1 目錄結構

```text
frontend/src/
├── main.tsx
├── App.tsx                         # 路由、全域版面、頂層 /ws/cubic 持久連線、環境模式同步與主動陪伴浮動 Toast
├── api/
│   ├── client.ts                   # 統一 fetch / 錯誤攔截 / BaseURL 封裝
│   ├── finance.ts                  # 記帳、帳戶/幣別/分類/標籤選項、近期交易刪除與會話隔離草稿 API
│   ├── agent.ts                    # 對話 SSE 串流、會話封存/刪除、人設 CRUD、L1 記憶編輯刪除 API
│   ├── scheduler.ts                # 排程、時間線與番茄鐘 API
│   ├── habits.ts                   # 習慣 CRUD（含每日/每週目標與 end_date）、打卡與熱力圖 API
│   ├── diary.ts                    # (M11A 新增) 日記清單、篩選與 CRUD API
│   ├── reports.ts                  # (M11A 新增) 月度報表查詢與即時產生 API
│   ├── proactive.ts                # 主動陪伴設定、規則 CRUD 與立即試跑 API
│   ├── discord.ts                  # Discord Bot 狀態、設定、即時啟停與測試推播 API
│   ├── google.ts                   # Google OAuth 授權、狀態、同步開關與立即推送 API
│   ├── settings.ts                 # 全域設定、功能模組開關（含 feature_diary_enabled）、命名 LLM 供應商 API
│   └── cubicWs.ts                  # /ws/cubic WebSocket Client（含指數退避重連與 30s 心跳）
├── stores/
│   ├── useCubicStore.ts            # 虛擬終端即時狀態、全域連線狀態與 TTL 倒數
│   └── useAppStore.ts              # 系統設定狀態、主題、appEnv (DEV/PROD) 與功能模組開關狀態
├── components/
│   ├── layout/                     # Navbar, StatusBadges, ProactiveToast
│   ├── finance/                    # QuickExpenseForm, TagSelector, CategoryDonutCard, RecentTransactionsCard
│   ├── agent/                      # ChatMessageBubble, ConversationSidebar, AgentChatInput, DraftConfirmCard, AgentMemoryPanel, ProfileFactCard, PersonaEditorModal
│   ├── diary/                      # (M11A 新增) DiarySidebar, DiaryWorkspace（內嵌於 AgentPage 與歷史會話切換）
│   ├── timeline/                   # TimelineCharts（日/週/月統計圓餅圖與柱狀圖）
│   ├── reports/                    # (M11A 新增) MonthlyReportView（內嵌於 TimelinePage 統計子分頁）
│   ├── habits/                     # HabitHeatmap, HabitCard（每日/週雙模式）, HabitFormModal
│   ├── settings/                   # DismissibleNoticeBanner (M11A), LlmProviderPanel, FeatureModulesPanel, ProactiveCompanionPanel, DiscordChannelPanel, GoogleSyncPanel, CubicSimulatorCard
│   └── virtual-cubic/              # 68×46mm (aspect-[68/46]) 虛擬 HoloCubic 模擬器
└── pages/
    ├── DashboardPage.tsx           # 總覽：多幣別切換 + 快速記帳 + 近期交易 + Firefly 連結 + VirtualCubic
    ├── AgentPage.tsx               # 左側支援「💬 對話 / 📓 日記」切換（日記開關啟用時顯示）、聊天室與記憶面板
    ├── TimelinePage.tsx            # 支援「📅 時間線與番茄鐘 / 📊 月度總結報表」子分頁切換
    ├── HabitsPage.tsx              # 每日與每週彈性習慣分組統計、打卡卡片與 52 週 GitHub 熱力圖
    └── SettingsPage.tsx            # 功能模組開關、LLM 供應商、主動陪伴、Discord Bot、Google 同步（含可勾選隱藏＋恢復教學提示）、Firefly 與終端測試
```

### 5.2 多語系（i18n）輕量策略（防 Token 浪費原則）

- **不自製 `scan_i18n.py` 掃描腳本**。
- **前後端職責分離**：後端 API 欄位與錯誤碼維持英文、使用者資料支援 UTF-8；前端待 Phase 2A 核心穩定後視額度於選配 M13 導入 `react-i18next`。

---

## 6. 基礎設施與部署架構（`infra/`）

### 6.1 兩種 Compose 檔案的明確分工與輕重選配套件支援

1. **`infra/docker-compose.dev.yml`（開發期專用）**：僅啟動隔離 `wasat-firefly-dev`（Port `18080`）與獨立資料庫，不碰宿主機真實 `firefly-iii`。
2. **`infra/docker-compose.yml`（正式自用與開源發佈，v0.4.0+）**：
   - 輕重分離（方案 A）：輕量 `discord.py>=2.4.0` 與 `httpx` 列於核心 `requirements.txt` 開箱即用；重型選配（`litellm`、未來 `sqlite-vec`）隔離於 `requirements-optional.txt` 並由 `INSTALL_OPTIONAL: ${INSTALL_OPTIONAL:-false}` 控制。
   - `wasat-backend` 僅 `expose: ["8000"]` 不佔用宿主機 Port `8000`；`wasat-frontend` 透過 Nginx 代理 `/api` 與 `/ws` 至後端（Port `3000`）；支援 `extra_hosts: ["host.docker.internal:host-gateway"]` 與 `--profile with-firefly`。

### 6.2 跨平台路徑與環境變數規範

- Python 一律使用 `pathlib.Path`，嚴禁硬編碼反斜線 `\` 或磁碟機代號。
- 敏感憑證僅存於 `.env` 或 SQLite Fernet 加密欄位，回傳前端一律遮罩；前端表單禁止預填遮罩值覆蓋既有密鑰。

---

## 7. Phase 2A 擴充契約（M7–M10.1 已完成；v2.2 詳定 M11A，預留 M12 / M11B）

### 7.1 Milestone 7–10.1（已完成）
- **M7**：習慣追蹤熱力圖（`habits/`、`HabitsPage`）。
- **M8 / 8.1**：人設主動陪伴引擎（`proactive/`）、功能開關、人設 CRUD、Optimistic UI + Markdown + DEV 分流、Firefly 分頁分類/選配 Tags/預設 `Cash account`、L1 畫像編輯刪除。
- **M9 / 9.1**：Discord Bot 通道（6 顆零 Token 指令含 `/help`、即時開關、單輪多筆草稿與會話隔離、帳戶原生幣別繼承、警告前置鎖定、習慣 `end_date` 與 `create_habit`）。
- **M10 / 10.1**：排程提醒人設化寫入主對話串並推播全通道、Google Calendar & Tasks 純 `httpx` 單向推送（`schedule` → Event、`todo`/`reminder`/帶 `end_date` 習慣 → Task）、新對話不黏舊會話與 OAuth Secret 防遮罩覆寫修復。

### 7.2 關鍵收尾修正（併入 M11A 第 0 項）
1. **打通 Agent 工具與 Google 自動推送**：確保 `agent/tools.py` 的 `create_schedule` 與 `agent/habit_tools.py` 的 `create_habit` 透過 `scheduler/service.py` 與 `habits/service.py` 執行寫入，使 `ScheduleChangedEvent` / `HabitChangedEvent` 必定觸發並自動推送至 Google Calendar / Tasks；`list_schedules` 同步附帶唯讀 `synced_providers: list[str]`（查詢 `external_sync_links`，零跨模組 import），讓 Agent 與介面清楚得知同步狀態。
2. **設定頁教學提示可勾選隱藏＋恢復按鈕 ＋ Discord `/help` 文案對齊**：
   - 更新 Discord 面板副標題為 `6 顆零 Token 快捷指令（/help, /summary, /habit, /today, /pomo, /new）`。
   - 抽出 `DismissibleNoticeBanner.tsx`：為 Discord「Message Content Intent」提醒與 Google「7 天測試期／Production」提醒加上「`☐ 我已完成設定（隱藏提示）`」確認框（存於 `localStorage`）；隱藏後於面板右上角顯示精簡的 **「📖 設定指引」** 按鈕隨時可回復顯示（在 `development` 模式下預設保留可見或提供顯著恢復入口，為未來開源引導教學打底）。

### 7.3 Milestone 11A — 週目標習慣 ＋ 可選日記模組 ＋ 月度自動總結報表（本次執行）

1. **週目標習慣（`habits/` 增量升級）**：
   - `habits` 表新增 `frequency_type`（`'daily'` | `'weekly'`，預設 `'daily'`）與 `target_per_week`（`INT NULL`）。
   - **分開計算、各自呈現在 UI、月報正規化平均**：
     - 每日型顯示 `今日 X/Y · 連續 N 天`；每週型依使用者 IANA 時區之 ISO 週（週一至週日）統計「有打卡天數（或達標次數）」，顯示 `本週 X/Y 天 · 連續 N 週`，本週進行中與休息日絕不中斷連勝。
     - `HabitsPage` 頂部統計列分開顯示「今日每日習慣完成」與「本週彈性習慣進度」；365 天熱力圖共用且可依膠囊篩選單一習慣。
     - `proactive/prompt_builder.py`、Discord `/today` 與 `/habit`、Agent `create_habit` 同步支援每日／每週分組顯示。
2. **可選輕量日記模組（`backend/app/diary/`，內嵌於 `AgentPage`）**：
   - 正式啟用 `feature_diary_enabled` 開關（預設 `true`，於 `SettingsPage` 的 `FeatureModulesPanel` 可自由開關；關閉僅隱藏介面與停用日記工具，不刪資料）。
   - 提供 `diary_entries` ＋ `diary_fts`（1–2 字 CJK 自動降級 `LIKE`），支援心情列舉（`happy`/`calm`/`tired`/`anxious`/`excited`/`neutral`）、標題、Markdown 內文與選配標籤。
   - 註冊 Agent 工具 `write_diary`（僅於使用者明確交代或同意時寫入）與 `search_diary`（供日常對話回溯）。
   - **UI 設計**：不新增頂部導覽頁籤；於 `AgentPage` 左側欄頂部提供 **`[💬 對話] | [📓 日記]`** 切換鈕（當 `feature_diary_enabled` 為 `true` 時顯示），切至日記模式即可瀏覽月份日記清單、搜尋與編寫 Markdown 日記。
3. **月度自動總結報表（`backend/app/reports/`，內嵌於 `TimelinePage`）**：
   - 聚合當月 4 大維度快照存入 `monthly_reports.metrics_json`：
     - **財務（Firefly III，離線標記略過）**：嚴格**依幣別分組**計算當月支出、收入、結餘、前 4 大分類與較上月增減比例（絕不跨幣別相加）。
     - **時間與專注**：番茄鐘總顆數與專注分鐘數、已完成排程／待辦數量與分類分佈。
     - **習慣達成**：分列每日型與每週型各自達標率（每日為 $\min(100\%, \frac{\text{達標天數}}{\text{有效天數}})$，每週為 $\min(100\%, \frac{\text{打卡天數}}{\text{target\_per\_week} \times \text{週數}})$ 及達標週數），再以各啟用習慣達標率取平均作為綜合達成率。
     - **日記心情（若啟用且有資料）**：當月心情分佈統計與精選摘錄。
   - 呼叫背景 **Worker LLM** 套用當前啟用人設生成溫暖有見解的月度總結信（`summary_md`；LLM 離線時優雅降級為純數據 Markdown 摘要）。
   - **排程與 Docker 晚開自動補跑機制**：
     - `APScheduler` 排程於 **每月 1 號 09:00（使用者 IANA 時區）** 自動產生**上個月（`prev_month`）**完整報表並透過 `ProactiveMessageEvent` 推播精華至 Discord 與 Web。
     - **啟動補跑防漏（Startup Catch-up）**：FastAPI `lifespan.py` 啟動完成後以背景非同步任務檢查——若開啟了回顧模組、目前當地日期為該月 1 號 09:00 之後（包含 1 號 10:00 才開 Docker，或該月 2–7 號間開機）、`monthly_reports` 尚無 `prev_month` 紀錄、且上個月存在至少 1 筆本地紀錄或帳務資料（防止全新空庫首裝誤觸發），即立刻補跑生成並推播（因 `report_month` 具 `UNIQUE` 保護，當日重啟絕不重複推播）。
   - **UI 設計**：於 `TimelinePage` 頂部新增 **`[📅 時間線與番茄鐘] | [📊 月度總結報表]`** 切換，支援切換月份檢視 KPI 卡片、多幣別收支條、習慣達成榜、心情分佈、人設總結信與「立即產生／重新計算」鈕。

### 7.4 後續排程（M12 → M11B）
- **M12 — Google 雙向同步（推薦 `gemini-4-argon`）**：`APScheduler` 增量拉取（`syncToken` / `updatedMin`）、`external_etag` 變更比對、防同步迴圈與手動雙向同步。
- **M11B — 選配 `sqlite-vec` 語意記憶外掛（推薦 `gemini-4-hydrogen`）**：獨立列於 `requirements-optional.txt`，零本地 PyTorch（純 `httpx` 呼叫 OpenAI 相容 `/embeddings` 端點），與 FTS5 採 Hybrid 混合召回，未安裝時 100% 平滑降級。