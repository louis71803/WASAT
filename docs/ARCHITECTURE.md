# W.A.S.A.T. 系統架構設計書（Architecture Specification）

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **版本**：v2.4（完整無刪減版：保留 v2.3 全部規格與 JSON 契約，補齊 M12 / M12.1 落地狀態與拆分後檔案結構，並詳定第 7.3 節 Milestone 11B「選配語意向量記憶 L2 Hybrid Search — 支援共用命名供應商與獨立外部 OpenAI 相容 Embedding API、雙引擎 `sqlite-vec`/Python 餘弦檢索與可選自動語意召回 Top-3」完整契約）  
> **基準文件**：`docs/PROJECT_BLUEPRINT.md` (v1.3)、`docs/REFERENCE_AUDIT.md`、`docs/PHASE2A_ROADMAP.md`  
> **適用對象**：開發者、開源貢獻者，以及協作 AI（OpenClaw / Antigravity）

---

## 1. 架構總覽與模組依賴規則

W.A.S.A.T. 採用 **「模組化單體後端（Modular Monolith）＋ 內部事件匯流排（EventBus）＋ 純 SPA 前端 ＋ 反向 WebSocket 硬體閘道」** 架構。這能在保持單一專案好部署的同時，徹底杜絕跨模組循環依賴與義大利麵程式碼。

### 1.1 端到端資料流圖

```text
[Web Dashboard / Virtual Cubic]    [(P2A) Discord Bot]    [(P2A) Google Cal/Tasks]    [(P2B) HoloCubic HW]
       | HTTP REST / SSE / WS            | Bot API             ^  v HTTPS REST (OAuth)       | LAN WebSocket
=======v=================================v=====================|==|==========================v=============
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
     | - L1 + Hybrid |      | - Timeline CRUD |      | - Tags / Transfer |
     |   FTS5/Vector |----->| diary/ & habits/|      +---------+---------+
     +-------+-------+      +--------+--------+                |
             |                       |  ^ (Pull w/ emit=False) |
             v                       |  |                      |
     +---------------+               |  |         +------------+------------+
     | llm/          |               |  |         | Publish Domain Events
     | - OpenAI SDK  |               v  |         v
     | - Embeddings  |      +-----------------------------------------------+
     | - (Opt)LiteLLM|      |          core/events.py (EventBus)            |
     +---------------+      +-------+---------------+---------------+-------+
                                    |               |               |
                                    v               v               v
                            +--------------+ +-------------+ +---------------------+
                            | cubic_gateway| | proactive/  | | integrations/google |
                            | - 4-State Hub| | reports/    | | - Push (EventBus)   |
                            | - Ack -> IDLE| | discord/    | | - Pull (APScheduler)|
                            |              | | vector_mem  | +---------------------+
                            +--------------+ +-------------+
```

### 1.2 嚴格模組依賴矩陣（防循環引用）

| 模組 | 允許依賴的內部模組 | 嚴格禁止依賴 |
| :--- | :--- | :--- |
| `core/` | 無（最底層基礎設施） | 禁止 import 任何業務模組 |
| `llm/` | `core/`（含 `embedding_client.py` 呼叫 OpenAI 相容 `/embeddings`） | `agent/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `finance/` | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `scheduler/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `scheduler/` | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `habits/` (P2A) | `core/`（可向 `EventBus` 發佈事件） | `agent/`, `cubic_gateway/`, `llm/`, `finance/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `diary/` (P2A) | `core/`（新增/更新/刪除日記時向 `EventBus` 發佈 `MemoryIndexRequestedEvent` / `MemoryDeleteRequestedEvent`，絕不直接 import `agent/` 或 `llm/`） | `agent/`, `cubic_gateway/`, `llm/`, `finance/`, `scheduler/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `reports/` |
| `agent/` | `core/`（發佈 `UserRepliedEvent` 與訂閱 `MemoryIndexRequestedEvent`/`MemoryDeleteRequestedEvent`）, `llm/`, `finance/`（透過 Tool）, `scheduler/`（透過 Tool）, `habits/`（透過 Tool）, `diary/`（透過 Tool） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`（通知與外部同步一律透過 `EventBus` 發佈） |
| `proactive/` (P2A) | `core/`（訂閱 `ReminderTriggeredEvent`）, `llm/`, `agent/`（讀取人設、畫像與寫入主對話串）, `scheduler/`, `habits/`, `finance/`（唯讀）, `diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`（一律透過 `EventBus` 推播） |
| `reports/` (P2A) | `core/`（發佈 `ProactiveMessageEvent`）, `llm/`, `agent/`（讀取人設與畫像）, `finance/`（唯讀）, `scheduler/`（唯讀）, `habits/`（唯讀）, `diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/` |
| `cubic_gateway/` | `core/`（訂閱 `EventBus`，含 `UserRepliedEvent` 自動歸位 `IDLE`） | `agent/`, `llm/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `integrations/` (P2A) | `core/`（訂閱 `EventBus`）, `scheduler/`（拉取寫入時傳 `emit_event=False` 防迴圈）, `habits/`（唯讀帶截止日習慣） | `agent/`, `llm/`, `cubic_gateway/`, `channels/`, `proactive/`, `diary/`, `reports/` |
| `channels/` (P2A) | `core/`（訂閱 `EventBus`、發佈 `UserRepliedEvent`）, `agent/`, `scheduler/`, `finance/`, `habits/` | `cubic_gateway/`, `proactive/`, `integrations/`, `reports/` |

> **設計核心**：
> 1. 當 `agent/` 建立、修改、勾選完成或刪除排程／任務時，**必須呼叫 `scheduler/service.py`**，確保 `ScheduleChangedEvent` / `ScheduleDeletedEvent` 必定發佈並即時推送至 Google Calendar / Tasks。
> 2. 當 `integrations/google/pull_service.py` 從 Google 拉回手機端的異動並更新本地 SQLite 時，呼叫 `scheduler/service.py` 必傳 **`emit_event=False`**，徹底杜絕雙向同步無限迴圈。
> 3. 當使用者在 Web 或 Discord 回覆訊息時，發佈 `UserRepliedEvent` 通知 `cubic_gateway` 將進行中的 `AGENT_NOTIFY` 立即歸位為 `IDLE`。
> 4. 當新對話訊息或新日記寫入／刪除時，透過 `EventBus` 發佈 `MemoryIndexRequestedEvent` / `MemoryDeleteRequestedEvent`；由 `agent/vector_memory.py` 以非阻塞背景任務（自開獨立 SQLite 短連線）完成向量生成與清理，既遵守 `diary/` 不得依賴 `agent/` 的鐵律，亦絕不阻塞主對話或日記操作。

---

## 2. 後端模組設計（`backend/`）

後端採用 **Python 3.11+（Conda 環境 `wasat` ＋ `requirements.txt`）＋ FastAPI ＋ Pydantic v2 ＋ SQLite（`aiosqlite` / SQLAlchemy 2.0 Async）**。

### 2.1 目錄與檔案職責

```text
backend/
├── requirements.txt            # 核心必裝套件（FastAPI, Pydantic, aiosqlite, APScheduler, httpx, openai, cryptography, pyyaml, discord.py）
├── requirements-optional.txt   # 重型或選配加速套件（litellm, sqlite-vec>=0.1.6；未安裝仍可由純 Python 餘弦引擎零報錯運作）
├── requirements-dev.txt        # 開發測試套件（pytest, pytest-asyncio, respx, ruff）
├── tests/                      # pytest 單元與 API 測試（全數使用記憶體 SQLite 與 Mock Firefly / Discord / Google / Embedding）
└── app/
    ├── main.py                 # 極簡 FastAPI 進入點（< 80 行紅線）
    ├── api_router.py           # 集中掛載所有模組 Routers
    ├── core/
    │   ├── lifespan.py         # FastAPI Lifespan 啟停管理（DB / Scheduler / Proactive / MonthlyReport / CubicHub / Discord / GoogleSync / VectorMemory）
    │   ├── config.py           # Pydantic BaseSettings（讀取 .env，全面使用 pathlib.Path）
    │   ├── database.py         # SQLite 連線管理、WAL 模式與平滑遷移
    │   ├── schema_ddl.py       # 集中資料表與 FTS5 DDL 定義（含 memory_embeddings）
    │   ├── security.py         # Fernet 對稱加密（資料庫內敏感 API Key / Bot Token / OAuth Token / Embedding Key 加解密與遮罩）
    │   ├── events.py           # 輕量級 Async EventBus（含 UserRepliedEvent、MemoryIndexRequestedEvent、MemoryDeleteRequestedEvent）
    │   └── schemas.py          # 共用分頁、錯誤回應模型
    ├── llm/
    │   ├── base.py             # LLMClient 抽象介面與統一 Message/ToolCall 型別
    │   ├── openai_client.py    # 預設路徑：官方 openai AsyncOpenAI SDK（支援本機 Ollama / LiteLLM Proxy 免 Key）
    │   ├── litellm_client.py   # 進階選配：延遲載入 litellm（未安裝時優雅報錯，不影響啟動）
    │   ├── embedding_client.py # (M11B 新增) 純 httpx 非同步呼叫標準 OpenAI 相容 POST {base_url}/embeddings（共用供應商或獨立外部 API，本機免 Key）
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
    │   ├── pomodoro.py         # UTC 牆鐘番茄鐘狀態機 + 背景 1 秒非同步 Tick 迴圈，即時透過 EventBus 推播進度
    │   ├── service.py          # 排程、待辦、提醒 CRUD（支援 emit_event=True/False 防迴圈，substr 日期篩選，附 synced_providers）
    │   ├── timeline.py         # 日/週/月時間線聚合與分類耗時統計（待辦/全天計 0 分鐘防假 1439 分鐘）
    │   ├── schemas.py          # 排程與時間線模型（含 is_all_day 與 max_delay_hours）
    │   └── router.py           # /api/v1/scheduler/* 與 /api/v1/timeline/*
    ├── habits/                 # (Phase 2A — M7 / M9.1 / M11A) 每日與每週彈性習慣追蹤
    │   ├── schemas.py          # 習慣（含 frequency_type, target_per_week, end_date）、打卡紀錄、Streak 與熱力圖格點模型
    │   ├── streaks.py          # 每日連續天數與每週（ISO 週）連續週數純計算邏輯
    │   ├── enrichment.py       # 習慣進度與連勝彙整輔助
    │   ├── service.py          # 習慣 CRUD（統一發佈 HabitChangedEvent / HabitDeletedEvent）、依時區打卡/撤銷
    │   ├── heatmap.py          # 365 天 0..4 五階強度熱力圖聚合
    │   └── router.py           # /api/v1/habits/*
    ├── diary/                  # (Phase 2A — M11A，可選模組) 輕量個人日記與 FTS5 檢索
    │   ├── schemas.py          # 日記建立/更新/列表/搜尋模型（含 mood 列舉與 tags）
    │   ├── service.py          # 日記 CRUD（發佈 MemoryIndexRequestedEvent / MemoryDeleteRequestedEvent）、FTS5/LIKE 檢索與心情統計
    │   └── router.py           # /api/v1/diary/*
    ├── reports/                # (Phase 2A — M11A) 月度自動總結報表引擎
    │   ├── schemas.py          # 月報結構化指標（多幣別隔離財務、時間線/番茄鐘、每日/週習慣、日記心情）與報表回應模型
    │   ├── aggregator.py       # 跨模組唯讀資料聚合
    │   ├── service.py          # 呼叫背景 Worker LLM 套用人設生成月度總結、持久化至 monthly_reports 與 EventBus 推播
    │   ├── scheduler.py        # 每月 1 號 09:00（使用者時區）排程 ＋ Docker 晚開啟動補跑檢查（冪等防重複）
    │   └── router.py           # /api/v1/reports/*
    ├── proactive/              # (Phase 2A — M8 / M10) 人設對話式主動陪伴、定期回顧與排程提醒人設化
    │   ├── schemas.py          # 陪伴規則、免打擾與 Worker 設定模型
    │   ├── prompt_builder.py   # 生活上下文組裝器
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
    │       ├── manager.py      # 非同步 Bot 生命週期管理器（多筆草稿發送、訂閱 ProactiveMessageEvent、回覆時發佈 UserRepliedEvent）
    │       └── router.py       # /api/v1/channels/discord/*
    ├── integrations/           # (Phase 2A — M10 / M12 / M12.1) 外部日曆與任務雙向整合層（純 httpx 非同步）
    │   └── google/
    │       ├── schemas.py      # Google 設定、連線狀態與雙向同步統計模型
    │       ├── oauth_base.py   # OAuth 基礎配置與遮罩防覆寫保護
    │       ├── oauth.py        # OAuth 2.0 授權網址、CSRF state 校驗、Callback 換 Token、Fernet 加密
    │       ├── token_refresh.py# Access Token 到期前 60 秒自動 Refresh
    │       ├── calendar_client.py # Google Calendar API v3 非同步封裝（upsert/delete + syncToken 增量拉取與 410 重置）
    │       ├── tasks_client.py # Google Tasks API v1 非同步封裝（upsert/delete + updatedMin 含已完成/已刪除拉取）
    │       ├── sync_handlers.py# 獨立短連線 EventBus 推送處理器
    │       ├── sync_service.py # 單向推送邏輯與雙向全量同步協調（含 asyncio.Lock 防併發衝突）
    │       ├── pull_helpers.py # 過去行程狀態判定與欄位正規化輔助
    │       ├── pull_service.py # 增量拉取 Google Calendar & Tasks、etag 比對與防迴圈本地寫入
    │       ├── scheduler.py    # APScheduler 週期性雙向拉取排程註冊與動態重載
    │       └── router.py       # /api/v1/integrations/google/*（OAuth Callback 採 302 Redirect 回前端，零 HTML）
    ├── agent/
    │   ├── loop.py             # 受控對話迴圈（可選自動語意召回注入、單輪多筆草稿、工具輪次持久化、發佈 UserRepliedEvent）
    │   ├── history.py          # 滑動視窗載入（DESC->reversed、當地 [MM/DD HH:MM] 時間戳、孤兒 tool 修剪）與工具輪次寫入
    │   ├── conversations.py    # 歷史會話封存/隱藏、改名與刪除（100% 保護 L1 記憶並同步清理對應向量索引）
    │   ├── tool_definitions.py # 工具 Schema 定義（含排程修改/勾選/刪除、番茄鐘查詢、日記、週習慣、L1 刪除）
    │   ├── tools.py            # 工具執行派發註冊表
    │   ├── schedule_tools.py   # list_schedules、update_schedule、complete_schedule、delete_schedule、get_pomodoro_status
    │   ├── profile_tools.py    # L1 長期用戶偏好寫入（save_user_preference）與精準刪除（delete_user_preference）
    │   ├── habit_tools.py      # list_habits、create_habit（含 frequency_type, target_per_week, end_date）與 log_habit
    │   ├── diary_tools.py      # write_diary 與 search_diary 工具實作（依 feature_diary_enabled 生效）
    │   ├── persona.py          # Markdown 人設 CRUD、語言自適應、即時番茄鐘狀態與 Firefly 上下文注入
    │   ├── memory.py           # L1 用戶畫像 CRUD（含 PATCH/DELETE）+ 統一搜尋入口（呼叫 hybrid_search）
    │   ├── semantic_config.py  # (M11B 新增) 語意記憶設定讀寫、遮罩防覆寫與引擎狀態偵測（sqlite-vec vs python-cosine）
    │   ├── vector_memory.py    # (M11B 新增) 雙引擎向量索引、EventBus 非阻塞背景寫入/清理、批次補建/重建索引
    │   ├── hybrid_search.py    # (M11B 新增) FTS5/LIKE ＋ 向量餘弦 RRF 混合召回、以及可開關之自動語意召回 Top-3 格式化
    │   ├── semantic_router.py  # (M11B 新增) /api/v1/agent/memory/semantic/* 設定、測試、重建與清空端點
    │   ├── schemas.py          # 對話請求/回應與 SSE 串流事件格式
    │   └── router.py           # /api/v1/agent/*
    ├── cubic_gateway/
    │   ├── protocol.py         # WebSocket 封包 Pydantic 模型（後端統一以 Unicode 字元數強制截斷）
    │   ├── state_machine.py    # 四態切換引擎（IDLE / FINANCE_POPUP / POMODORO / AGENT_NOTIFY）
    │   ├── hub.py              # 多連線 WS Manager + 背景週期性 IDLE 時鐘刷新 + 瞬態 TTL 自動歸位 + UserRepliedEvent 自動清除通知
    │   └── router.py           # /ws/cubic 與 /api/v1/cubic/*
    └── settings/
        ├── providers.py        # 命名 LLM 供應商設定檔 CRUD、切換啟用中供應商與 LiteLLM YAML 匯入
        ├── service.py          # 系統設定讀寫（LLM 設定、功能模組開關含 feature_diary_enabled、時區、Firefly 連線測試）
        └── router.py           # /api/v1/settings/*
```

### 2.2 雙軌 LLM 抽象層、命名供應商、Worker 與 Embedding 路由（`llm/` + `settings/providers.py`）

為兼顧「開源新手開箱即用」、「本機模型（Ollama / LiteLLM Proxy）零摩擦接入」與「進階玩家多模型與背景成本控制」，所有上層邏輯一律只呼叫 `LLMClient`（對話）或 `EmbeddingClient`（向量）：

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
- **路徑 B（`provider_mode = "litellm"`，選配）**：獨立列於 `backend/requirements-optional.txt`，程式內以延遲 `import litellm` 載入，未安裝時預設環境可零報錯啟動。
- **本機端點免金鑰放行**：當 `base_url` 指向 `localhost`、`127.0.0.1`、`::1` 或 `host.docker.internal` 時，若 `api_key` 為空，後端自動填入佔位字串（如 `"local-no-key"`），**嚴禁誤報 `API key is not configured`**（對話與 Embedding 端點皆適用）。
- **選配背景 Worker 路由**：`llm/factory.py` 提供 `get_llm_client_for_provider(provider_id: int | None)`；當 `proactive` 或 `reports` 執行背景任務時優先使用 `worker_provider_id`。
- **選配 Embedding 客戶端（M11B 新增，`llm/embedding_client.py`）**：
  - 純用既有 `httpx.AsyncClient` 呼叫標準 OpenAI 相容端點 `POST {base_url}/embeddings`，**零本地 PyTorch 依賴**。
  - 支援雙模式來源：
    1. **共用既有命名供應商（`source_mode = "provider"`）**：從 `llm_providers` 讀取既有 `base_url` 與解密後的 `api_key`，搭配所選模型（如 LiteLLM Proxy 的 `wasat-embed`）。
    2. **獨立自訂外部服務（`source_mode = "custom"`）**：讀取 `app_settings` 中獨立的 `embedding_custom_base_url`、`embedding_custom_api_key`（Fernet 加密，本機端點免 Key）與 `embedding_model`，支援任意外部 OpenAI / Gemini / Ollama / OpenRouter Embedding API。

### 2.3 Firefly III 雙軌保護、多幣別、標籤與兩階段確認適配器（`finance/`）

- **零侵入原則與 80/20 邊界**：僅呼叫 Firefly III 官方 `/api/v1/` 端點（使用 `Authorization: Bearer <PAT>` 與 `Accept: application/json`）。**嚴禁由 Agent 自動建立 Firefly 帳戶或幣別**。
- **多幣別防呆統計、帳戶原生幣別繼承與兩階段確認（HITL）**：嚴禁跨幣別混加；未指定幣別時自動繼承資產帳戶之 `currency_code`；支援單輪多筆草稿與 `conversation_id` 隔離；Firefly `422` 與 `503` 明確分流。

### 2.4 Agent 短期記憶滑動視窗、時間感知、人設 CRUD 與 L1/L2 記憶管理

- **短期記憶滑動視窗與時間戳（M11.1 / M12.1）**：`agent/history.py` 以 `ORDER BY id DESC LIMIT 40` 取得最新訊息再反轉為時間正序，自動修剪孤兒 `tool` 訊息，並在送入 LLM 的歷史 `user`/`assistant` 文字前加上使用者當地時區 `[MM/DD HH:MM]` 前綴（不動 DB 原文與前端顯示）。
- **語言自適應、人設生命週期與即時狀態**：預設人設跟隨使用者語言回覆；System Prompt 動態注入當前當地時間、即時番茄鐘狀態、Firefly 帳戶/分類/標籤摘要、L1 用戶畫像，以及（若使用者於設定頁開啟）L2 自動語意召回 Top-3 片段。
- **L1 偏好管理**：提供 `save_user_preference` 與 `delete_user_preference` 工具，及前端「L1 畫像」面板行內編輯與刪除。

---

## 3. SQLite 單一核心資料庫設計

所有 W.A.S.A.T. 自有資料集中儲存於單一 SQLite 檔案（預設 `data/wasat.db`），啟動時強制執行：
- `PRAGMA journal_mode=WAL;`
- `PRAGMA foreign_keys=ON;`
- `PRAGMA busy_timeout=5000;`

### 3.1 核心資料表（Phase 1 + M7–M12.1 + M11B）

| 資料表 | 用途 | 關鍵欄位 |
| :--- | :--- | :--- |
| `app_settings` | 系統與全域設定（含功能模組開關、主動陪伴與 Worker 設定、Discord 設定、Google OAuth 與雙向同步設定，以及 **M11B 語意記憶設定：`semantic_memory_enabled`、`semantic_auto_recall_enabled`、`semantic_auto_recall_top_k`、`semantic_auto_recall_min_score`、`embedding_source_mode`、`embedding_provider_id`、`embedding_model`、`embedding_custom_base_url`、`embedding_custom_api_key`（Fernet 加密）、`semantic_last_indexed_at`、`semantic_last_error`**） | `key` (PK), `value` (TEXT), `is_secret` (BOOL, 加密存放), `updated_at` |
| `llm_providers` | 命名 LLM 供應商設定檔 | `id` (PK), `name` (UNIQUE), `provider_mode`, `base_url`, `api_key_encrypted`, `default_model`, `cached_models_json`, `is_active`, `created_at`, `updated_at` |
| `personas` | 人設 Markdown（支援完整 CRUD） | `id` (PK), `name`, `content_md`, `is_active`, `updated_at` |
| `conversations` | 對話執行緒 | `id` (PK), `title`, `channel` (`web`/`discord`/`cubic`), `is_archived` (INT DEFAULT 0), `created_at`, `updated_at` |
| `messages` | 對話訊息與工具紀錄 | `id` (PK), `conversation_id` (FK), `role`, `content`, `tool_calls_json`, `created_at` |
| `messages_fts` | **FTS5 全文檢索虛擬表** | 以 Trigger 與 `messages.content` 同步（`trigram` tokenizer；1–2 字 CJK 自動降級 `LIKE`） |
| `user_profile_facts` | 長期用戶畫像（帶變更歷史，支援行內編輯與刪除） | `id` (PK), `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id` (NULLABLE), `updated_at` |
| `schedule_items` | 排程、待辦、提醒與時間線事件（與 Google Calendar & Tasks 雙向同步） | `id` (PK), `kind` (`schedule`/`todo`/`reminder`), `title`, `description`, `category`, `start_at`, `end_at`, `status` (`pending`/`done`/`cancelled`), `remind_at`, `max_delay_hours`, `notified_at`, `created_at` |
| `pomodoro_sessions` | 番茄鐘紀錄（同步寫入時間線） | `id` (PK), `task_title`, `duration_sec`, `elapsed_sec`, `status`, `started_at`, `ended_at` |
| `transaction_drafts` | 記帳待確認草稿（HITL，Web 與 Discord 共用） | `id` (PK), `conversation_id` (NULLABLE), `title`, `amount`, `currency`, `tx_type`, `source_name`, `destination_name`, `category`, `tags_json`, `tx_date`, `status`, `firefly_tx_id`, `created_at`, `updated_at` |
| `habits` | 習慣追蹤定義（支援每日與每週彈性目標及截止日） | `id` (PK), `name` (UNIQUE), `icon`, `color`, `unit`, `target_per_day`, `frequency_type`, `target_per_week`, `end_date`, `archived`, `created_at` |
| `habit_logs` | 每日習慣打卡紀錄 | `id` (PK), `habit_id` (FK → `habits.id` ON DELETE CASCADE), `log_date`, `count`, `note`, `created_at` |
| `proactive_rules` | 人設主動陪伴與定期回顧規則 | `id` (PK), `name`, `rule_type`, `trigger_type`, `interval_minutes`, `time_of_day`, `day_of_week`, `day_of_month`, `cron_expr`, `prompt_hint`, `enabled`, `last_triggered_at`, `created_at`, `updated_at` |
| `external_sync_links` | 外部日曆與任務雙向映射表 | `id` (PK), `entity_type`, `local_item_id`, `provider`, `external_id`, `external_etag`, `last_synced_at`, `UNIQUE(entity_type, local_item_id, provider)` + `idx_ext_sync_provider_ext_id` |
| `diary_entries` | 可選輕量日記表 | `id` (PK), `entry_date`, `title`, `mood`, `content`, `tags_json`, `source`, `created_at`, `updated_at` |
| `diary_fts` | 日記 FTS5 全文檢索虛擬表 | 以 Trigger 與 `diary_entries(title, content)` 同步（1–2 字 CJK 自動降級 `LIKE`） |
| `monthly_reports` | 月度自動總結報表快照 | `id` (PK), `report_month` (`YYYY-MM`, UNIQUE), `metrics_json`, `summary_md`, `generated_at`, `pushed_at` |
| `memory_embeddings` | **L2 語意向量記憶表（M11B 新增，支援任意維度與雙引擎檢索）** | `id` (PK), `source_type` (`message`\|`diary`), `source_id` (INT), `conversation_id` (INT NULL), `content_preview` (TEXT), `model_name` (TEXT), `dimensions` (INT), `embedding_blob` (BLOB, packed float32), `created_at` (TEXT), `UNIQUE(source_type, source_id)` + `idx_mem_emb_model_dim(model_name, dimensions)` + `idx_mem_emb_conv(conversation_id)` |

---

## 4. API 與 WebSocket 契約規範（Contracts）

### 4.1 REST API 端點總覽（前綴 `/api/v1`）

| 模組 | 方法與路徑 | 功能說明 |
| :--- | :--- | :--- |
| **Health** | `GET /health` | 服務健康狀態、`env`（`development`/`production`）、脫敏 `firefly_target`、Firefly 連線狀態、已連線終端數量 |
| **Settings** | `GET /settings` / `PUT /settings`<br>`POST /settings/test-llm` / `POST /settings/test-firefly` | 讀取（API Key 遮罩）與更新系統設定、功能開關及連通性測試 |
| **LLM Providers** | `GET/POST /settings/providers` · `PUT/DELETE /settings/providers/{id}` · `POST /settings/providers/{id}/activate`<br>`POST /settings/providers/fetch-models` · `POST /settings/providers/import-litellm-yaml` | 命名供應商 CRUD、切換啟用、`/v1/models` 探測與 LiteLLM YAML 安全匯入 |
| **Finance** | `GET /finance/options` · `GET /finance/summary?range=today\|month&currency=`<br>`POST /finance/transactions` · `GET /finance/transactions/recent?limit=10` · `DELETE /finance/transactions/{tx_id}` | 帳戶/幣別/分類/標籤選項、依幣別摘要、手動記帳、近期交易查詢與一鍵刪帳 |
| **Finance Drafts** | `GET /finance/drafts?status=pending&conversation_id=` · `POST /finance/drafts`<br>`POST /finance/drafts/{id}/confirm` · `POST /finance/drafts/{id}/cancel` | 指定會話待確認草稿、建立草稿、確認覆寫寫入 Firefly 或取消 |
| **Agent** | `POST /agent/chat`<br>`GET /agent/conversations?include_archived=false` · `GET/PATCH/DELETE /agent/conversations/{id}`<br>`GET/POST /agent/personas` · `PUT/DELETE /agent/personas/{id}`<br>`GET /agent/memory/profile` · `PATCH/DELETE /agent/memory/profile/{id}`<br>`GET /agent/memory/search?q=&limit=10` | SSE 對話串流（單輪多草稿、滑動視窗、可選自動語意召回）、會話管理、人設 CRUD、L1 畫像管理與 **Hybrid（FTS5 + 語意向量）混合檢索** |
| **Semantic Memory (M11B)** | `GET /agent/memory/semantic/status` · `PUT /agent/memory/semantic/config`<br>`POST /agent/memory/semantic/test`<br>`POST /agent/memory/semantic/reindex`<br>`DELETE /agent/memory/semantic/index` | 查詢語意記憶狀態與引擎（`sqlite-vec` / `python-cosine`）、更新設定（遮罩保護）、表單即時探測 Embedding 維度、一鍵補建/重建索引與清空索引 |
| **Scheduler** | `GET/POST/PATCH/DELETE /scheduler/items`<br>`GET /timeline?view=day\|week\|month&date=YYYY-MM-DD`<br>`POST /scheduler/pomodoro/start\|pause\|resume\|stop` · `GET /scheduler/pomodoro/current` | 排程/待辦/提醒 CRUD（附 `synced_providers`，支援 `emit_event`）、時間線聚合與 UTC 牆鐘番茄鐘控制 |
| **Habits** | `GET/POST /habits` · `PATCH/DELETE /habits/{id}`<br>`POST /habits/{id}/log` · `DELETE /habits/logs/{log_id}` · `GET /habits/heatmap?days=365&habit_id=` | 每日與每週彈性習慣 CRUD、打卡/撤銷、Streak 與 365 天熱力圖 |
| **Diary** | `GET /diary?month=YYYY-MM&q=&mood=` · `POST /diary` · `GET/PATCH/DELETE /diary/{id}` | 日記月份列表、關鍵字/心情篩選與完整 CRUD（自動觸發背景語意索引） |
| **Reports** | `GET /reports/monthly` · `GET /reports/monthly/{month}` · `POST /reports/monthly/{month}/generate` | 歷史月報清單、查詢指定月份報表與即時重算 |
| **Proactive** | `GET/PUT /proactive/config` · `GET/POST /proactive/rules` · `PATCH/DELETE /proactive/rules/{id}` · `POST /proactive/rules/{id}/trigger` | 主動陪伴全域設定、日/週/月陪伴與回顧規則 CRUD 與試跑端點 |
| **Discord** | `GET /channels/discord/status` · `PUT /channels/discord/config`<br>`POST /channels/discord/start` · `POST /channels/discord/stop` · `POST /channels/discord/test-notify` | Discord Bot 執行狀態、加密設定、免重啟即時開關與測試推播 |
| **Google Sync** | `GET /integrations/google/status` · `PUT /integrations/google/config`<br>`GET /integrations/google/auth-url?redirect_uri=` · `GET /integrations/google/callback`<br>`POST /integrations/google/disconnect`<br>`POST /integrations/google/sync-now?direction=both\|push\|pull` | Google OAuth 2.0 授權、雙向同步設定與手動即時推送／拉取／雙向同步 |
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

#### E. 即時同步與防重複彈窗規範

1. **IDLE 時鐘與下一日程自動刷新**：後端 `cubic_gateway/hub.py` 每 10 秒檢查變動並廣播，前端 `IdleView.tsx` 補上本地每秒刷新備援。
2. **番茄鐘 1 秒即時倒數同步**：後端 `scheduler/pomodoro.py` 以真實 UTC 牆鐘計算並每 1 秒透過 `EventBus` 發佈 `PomodoroUpdatedEvent`。
3. **瞬態狀態 TTL 後端歸位 ＋ 跨通道回覆自動清除**：`UserRepliedEvent` 立即將 `AGENT_NOTIFY` 歸位 `IDLE`，前端 `useCubicStore` 以 `dismissedNotifyTimestamp` 去重杜絕切頁重複彈窗。
4. **前端全域持久 WebSocket 連線**：掛載於最頂層 `App.tsx`。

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
│   ├── agent.ts                    # 對話 SSE 串流、會話封存/刪除、人設 CRUD、L1 記憶與 Hybrid 檢索 API
│   ├── semanticMemory.ts           # (M11B 新增) 語意記憶狀態、設定、測試維度、補建/重建與清空索引 API
│   ├── scheduler.ts                # 排程、時間線（含 synced_providers 與 is_all_day）與番茄鐘 API
│   ├── habits.ts                   # 習慣 CRUD（含每日/每週目標與 end_date）、打卡與熱力圖 API
│   ├── diary.ts                    # 日記清單、篩選與 CRUD API
│   ├── reports.ts                  # 月度報表查詢與即時產生 API
│   ├── proactive.ts                # 主動陪伴設定、規則 CRUD 與立即試跑 API
│   ├── discord.ts                  # Discord Bot 狀態、設定、即時啟停與測試推播 API
│   ├── google.ts                   # Google OAuth 授權、雙向開關、拉取間隔與立即雙向同步 API
│   ├── settings.ts                 # 全域設定、功能模組開關、命名 LLM 供應商 API
│   └── cubicWs.ts                  # /ws/cubic WebSocket Client（含指數退避重連與 30s 心跳）
├── stores/
│   ├── useCubicStore.ts            # 虛擬終端即時狀態、全域連線狀態、TTL 倒數與 dismissedNotifyTimestamp 去重
│   └── useAppStore.ts              # 系統設定狀態、主題、appEnv (DEV/PROD) 與功能模組開關狀態
├── components/
│   ├── layout/                     # Navbar, StatusBadges, ProactiveToast
│   ├── finance/                    # QuickExpenseForm, TagSelector, CategoryDonutCard, RecentTransactionsCard
│   ├── agent/                      # AgentChatArea, AgentDiarySection, ChatMessageBubble, ConversationSidebar, AgentChatInput, DraftConfirmCard, AgentMemoryPanel (顯示來源與語意相似度徽章), ProfileFactCard, PersonaEditorModal
│   ├── diary/                      # DiarySidebar, DiaryWorkspace
│   ├── timeline/                   # TimelineCharts, TimelineTodoList (過濾 todo/reminder + Google 同步徽章)
│   ├── reports/                    # MonthlyReportView, ReportMetricsCards
│   ├── habits/                     # HabitHeatmap, HabitCard, HabitFormModal
│   ├── settings/                   # DismissibleNoticeBanner, LlmProviderPanel, SemanticMemoryPanel (M11B 新增), FeatureModulesPanel, ProactiveCompanionPanel, DiscordChannelPanel, GoogleSyncPanel + GoogleSyncConfigFields + GoogleSyncActions, CubicSimulatorCard
│   └── virtual-cubic/              # 68×46mm (aspect-[68/46]) 虛擬 HoloCubic 模擬器
└── pages/
    ├── DashboardPage.tsx           # 總覽：多幣別切換 + 快速記帳 + 近期交易 + Firefly 連結 + VirtualCubic
    ├── AgentPage.tsx               # 左側支援「💬 對話 / 📓 日記」切換、聊天室與記憶面板
    ├── TimelinePage.tsx            # 支援「📅 時間線與番茄鐘 / 📊 月度總結報表」子分頁切換
    ├── HabitsPage.tsx              # 每日與每週彈性習慣分組統計、打卡卡片與 52 週 GitHub 熱力圖
    └── SettingsPage.tsx            # 功能模組開關、LLM 供應商、語意向量記憶 (M11B)、主動陪伴、Discord Bot、Google 雙向同步、Firefly 與終端測試
```

### 5.2 多語系（i18n）輕量策略（防 Token 浪費原則）

- **不自製 `scan_i18n.py` 掃描腳本**。
- **前後端職責分離**：後端 API 欄位與錯誤碼維持英文、使用者資料支援 UTF-8；前端待 Phase 2A Web 體驗全數定型後於選配 M13 導入 `react-i18next`。

---

## 6. 基礎設施與部署架構（`infra/`）

### 6.1 兩種 Compose 檔案的明確分工與輕重選配套件支援

1. **`infra/docker-compose.dev.yml`（開發期專用）**：僅啟動隔離 `wasat-firefly-dev`（Port `18080`）與獨立資料庫，不碰宿主機真實 `firefly-iii`。
2. **`infra/docker-compose.yml`（正式自用與開源發佈，v0.6.1+）**：
   - 輕重分離（方案 A）：核心 `requirements.txt` 維持輕量開箱即用（含 `discord.py`、`httpx`、以及內建純 Python 餘弦向量檢索備援）；進階選配（`litellm`、`sqlite-vec>=0.1.6`）隔離於 `requirements-optional.txt` 並由 `INSTALL_OPTIONAL: ${INSTALL_OPTIONAL:-false}` 控制。
   - `wasat-backend` 僅 `expose: ["8000"]`；`wasat-frontend` 透過 Nginx 代理 `/api` 與 `/ws`（Port `3000`）；支援 `extra_hosts: ["host.docker.internal:host-gateway"]` 與 `--profile with-firefly`。

### 6.2 跨平台路徑與環境變數規範

- Python 一律使用 `pathlib.Path`，嚴禁硬編碼反斜線 `\` 或磁碟機代號。
- 敏感憑證僅存於 `.env` 或 SQLite Fernet 加密欄位，回傳前端一律遮罩；前端表單禁止預填遮罩值覆蓋既有密鑰。

---

## 7. Phase 2A 擴充契約（M7–M12.1 已完成；v2.4 詳定 M11B）

### 7.1 Milestone 7–12.1（已完成）
- **M7**：習慣追蹤熱力圖（`habits/`、`HabitsPage`）。
- **M8 / 8.1**：人設主動陪伴引擎（`proactive/`）、功能開關、人設 CRUD、Markdown 聊天室、Firefly 標籤與 L1 畫像編輯刪除。
- **M9 / 9.1**：Discord Bot 通道（6 顆零 Token 指令含 `/help`、單輪多筆草稿與隔離、幣別繼承、習慣 `end_date` 與 `create_habit`）。
- **M10 / 10.1**：排程提醒人設化全通道聯動、Google Calendar & Tasks 單向推送、新對話與 OAuth Secret 防呆修復。
- **M11A / M11.1**：Agent 自動觸發 Google 推送、可隱藏教學提示、週目標習慣（ISO 週連勝）、可選輕量日記、月度自動總結報表（1 號 09:00 ＋ 晚開補跑）、短期記憶 `DESC->reversed` 滑動視窗修復。
- **M12 / M12.1 (`v0.6.1`)**：`loop.py` 拆出 `history.py` 與工具持久化、跨通道回覆消音、Agent 排程全控工具、Google 雙向增量同步與防迴圈、單日查詢與假 1439 分鐘修復、UTC 牆鐘番茄鐘、歷史當地時間戳前綴、待辦清單過濾與過去日曆自動完成。

### 7.2 Milestone 11B — 選配語意向量記憶（L2 Hybrid Search，本次執行）

#### A. 彈性雙模式 OpenAI 相容 Embedding 客戶端（`backend/app/llm/embedding_client.py`）
1. **純 `httpx.AsyncClient` 直連 `POST {base_url}/embeddings`（零本地 PyTorch）**：
   - **模式 A（`embedding_source_mode = "provider"`）**：直接複用既有命名供應商 `llm_providers` 的 `base_url` 與加密 `api_key`，搭配使用者所選模型名稱（例如 LiteLLM Proxy 的 `wasat-embed`）。
   - **模式 B（`embedding_source_mode = "custom"`）**：讀取獨立的 `embedding_custom_base_url`、`embedding_custom_api_key`（Fernet 加密儲存、遮罩防覆寫、本機端點免 Key）與 `embedding_model`，供開源用戶接任意外部／本機 Embedding API（Ollama `nomic-embed-text` / `bge-m3`、OpenAI `text-embedding-3-small`、Gemini 等）。
   - 提供表單即時探測 `test_embedding()`，回傳 `{ok, dimensions, latency_ms, message}`。

#### B. 雙引擎向量儲存與自動維度適配（`memory_embeddings` ＋ `agent/vector_memory.py`）
1. **單表 BLOB 儲存（相容任意維度與換模型）**：
   - `memory_embeddings` 存放 `source_type` (`'message'` | `'diary'`)、`source_id`、`conversation_id`、`content_preview`、`model_name`、`dimensions`、`embedding_blob`（`struct.pack(f"<{dim}f", *vec)`）與 `created_at`，具 `UNIQUE(source_type, source_id)` 確保冪等。
2. **自動雙引擎檢索與平滑降級**：
   - **高速模式（`sqlite-vec`）**：延遲嘗試 `import sqlite_vec` 並啟用 SQLite extension，以 `vec_distance_cosine(embedding_blob, ?)` 在 SQL 層計算餘弦距離。
   - **內建備援模式（`python-cosine`）**：未安裝 `sqlite-vec` 或 SQLite 環境未開啟 extension loading 時，自動平滑退回純 Python `struct.unpack` ＋ 餘弦相似度計算，零報錯開箱即用。
   - 檢索時嚴格過濾 `WHERE model_name = ? AND dimensions = ?`，並在狀態 API 回報 `mismatched_count` 提醒使用者於換模型後點擊「重建索引」。
3. **索引範圍與非阻塞 EventBus 管線**：
   - **納入索引**：`messages` 中 `role IN ('user', 'assistant')` 且去除空白後字數 $\ge 8$ 字者（自動略過 `role == 'tool'` 原始 JSON 與無意義短句）；以及 `diary_entries` 之標題與內文（`title + "\n" + content`）。
   - **非阻塞與清理**：新對話／新日記透過 `EventBus` 發佈 `MemoryIndexRequestedEvent`，由背景 `asyncio.create_task` 自開獨立短連線非同步生成向量（任何網路錯誤只記 `semantic_last_error`，絕不阻塞聊天或日記寫入）；刪除會話或日記時發佈 `MemoryDeleteRequestedEvent` 同步移除對應向量。

#### C. Hybrid 混合檢索（RRF）與可開關自動語意召回 Top-3（`agent/hybrid_search.py`）
1. **升級 `search_memory` 工具與 `GET /api/v1/agent/memory/search`**：
   - 同時執行 **FTS5 / LIKE 關鍵字檢索**（涵蓋 `messages` 與 `diary_entries`）與 **向量餘弦檢索**（過濾 `similarity < 0.35`）。
   - 以 RRF（Reciprocal Rank Fusion，$k = 60$）融合排序並去重，回傳每筆結果的 `source_type`（`message`/`diary`）、`match_type`（`keyword`/`semantic`/`hybrid`）、`similarity` 與當地時間戳；若語意記憶關閉或 Embedding 暫時離線，100% 平滑退回原本 FTS5 / LIKE。
2. **可開關「自動語意召回 Top-3」（預設關閉）**：
   - 於設定頁提供 `semantic_auto_recall_enabled`（預設 `false`）、`semantic_auto_recall_top_k`（預設 `3`，範圍 `1..5`）與 `semantic_auto_recall_min_score`（預設 `0.55`，範圍 `0.30..0.90`）。
   - 開啟時，`agent/loop.py` 在發送使用者訊息（字數 $\ge 6$ 字）前先執行一次高門檻語意檢索（**自動排除當前會話最近 40 筆訊息避免重複**，且設短逾時如 `4s` 失敗即略過絕不卡聊天），將命中的 Top-K 歷史記憶以精簡 `## Recalled Relevant Memories` 區塊注入 System Prompt。

### 7.3 後續體驗打磨與開源收尾（M12.5 / M13）
- **M12.5（規劃中）**：依實機長跑回饋細緻打磨對話說話流程、日記互動細節，並評估導入輕量 SQLite 版「背景記憶沉澱（Rolling Life Brief）」。
- **M13（選配）**：待 Phase 2A Web 介面全數定型後，導入 `react-i18next` 完成中英雙語切換。