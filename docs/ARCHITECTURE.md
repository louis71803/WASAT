# W.A.S.A.T. 系統架構設計書（Architecture Specification）

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **版本**：v2.3（完整無刪減版：保留 v2.2 全部規格與 JSON 契約，補齊 M11A / M11.1 已落地項目，並詳定第 7.3 節 Milestone 12「跨通道提醒自動銷毀防重跳 ＋ Agent 排程/任務勾選修改刪除工具 ＋ Google Calendar & Tasks 雙向增量同步與防迴圈機制」完整契約）  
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
     | - Memory/FTS5 |      | - Timeline CRUD |      | - Tags / Transfer |
     | - Diary/Sched |----->| diary/ & habits/|      +---------+---------+
     +-------+-------+      +--------+--------+                |
             |                       |  ^ (Pull w/ emit=False) |
             v                       |  |                      |
     +---------------+               |  |         +------------+------------+
     | llm/          |               |  |         | Publish Domain Events
     | - OpenAI SDK  |               v  |         v
     | - (Opt)LiteLLM|      +-----------------------------------------------+
     | - /models API |      |          core/events.py (EventBus)            |
     +---------------+      +-------+---------------+---------------+-------+
                                    |               |               |
                                    v               v               v
                            +--------------+ +-------------+ +---------------------+
                            | cubic_gateway| | proactive/  | | integrations/google |
                            | - 4-State Hub| | reports/    | | - Push (EventBus)   |
                            | - Ack -> IDLE| | discord/    | | - Pull (APScheduler)|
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
| `agent/` | `core/`（可發佈 `UserRepliedEvent`）, `llm/`, `finance/`（透過 Tool）, `scheduler/`（透過 Tool）, `habits/`（透過 Tool）, `diary/`（透過 Tool） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`（通知與外部同步一律透過 `EventBus` 發佈） |
| `proactive/` (P2A) | `core/`（訂閱 `ReminderTriggeredEvent`）, `llm/`, `agent/`（讀取人設、畫像與寫入主對話串）, `scheduler/`, `habits/`, `finance/`（唯讀）, `diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`（一律透過 `EventBus` 推播） |
| `reports/` (P2A) | `core/`（發佈 `ProactiveMessageEvent`）, `llm/`, `agent/`（讀取人設與畫像）, `finance/`（唯讀）, `scheduler/`（唯讀）, `habits/`（唯讀）, `diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/` |
| `cubic_gateway/` | `core/`（訂閱 `EventBus`，含 `UserRepliedEvent` 自動歸位 `IDLE`） | `agent/`, `llm/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/` |
| `integrations/` (P2A) | `core/`（訂閱 `EventBus`）, `scheduler/`（拉取寫入時傳 `emit_event=False` 防迴圈）, `habits/`（唯讀帶截止日習慣） | `agent/`, `llm/`, `cubic_gateway/`, `channels/`, `proactive/`, `diary/`, `reports/` |
| `channels/` (P2A) | `core/`（訂閱 `EventBus`、發佈 `UserRepliedEvent`）, `agent/`, `scheduler/`, `finance/`, `habits/` | `cubic_gateway/`, `proactive/`, `integrations/`, `reports/` |

> **設計核心**：
> 1. 當 `agent/` 建立、修改、勾選完成或刪除排程／任務時，**必須呼叫 `scheduler/service.py`**，確保 `ScheduleChangedEvent` / `ScheduleDeletedEvent` 必定發佈並即時推送至 Google Calendar / Tasks。
> 2. 當 `integrations/google/pull_service.py` 從 Google 拉回手機端的異動並更新本地 SQLite 時，呼叫 `scheduler/service.py` 必傳 **`emit_event=False`**，徹底杜絕雙向同步無限迴圈。
> 3. 當使用者在 Web 或 Discord 回覆訊息時，發佈 `UserRepliedEvent` 通知 `cubic_gateway` 將進行中的 `AGENT_NOTIFY` 立即歸位為 `IDLE`，避免跨裝置重複彈窗。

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
    │   ├── lifespan.py         # FastAPI Lifespan 啟停管理（DB / Scheduler / Proactive / MonthlyReport Catch-up / CubicHub / Discord / GoogleSync Pull）
    │   ├── config.py           # Pydantic BaseSettings（讀取 .env，全面使用 pathlib.Path）
    │   ├── database.py         # SQLite 連線管理、WAL 模式與平滑遷移
    │   ├── schema_ddl.py       # 集中資料表與 FTS5 DDL 定義
    │   ├── security.py         # Fernet 對稱加密（資料庫內敏感 API Key / Bot Token / OAuth Token 加解密與遮罩）
    │   ├── events.py           # 輕量級 Async EventBus（含 UserRepliedEvent 與排程/習慣變更事件）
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
    │   ├── service.py          # 排程、待辦、提醒 CRUD（支援 emit_event=True/False 防同步迴圈，附唯讀 synced_providers）與時間線聚合
    │   ├── schemas.py          # 排程與時間線模型（含 max_delay_hours 過期保護視窗）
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
    │   ├── service.py          # 日記 CRUD、FTS5/LIKE 關鍵字檢索與當月心情分佈統計
    │   └── router.py           # /api/v1/diary/*
    ├── reports/                # (Phase 2A — M11A) 月度自動總結報表引擎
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
    │       ├── manager.py      # 非同步 Bot 生命週期管理器（多筆草稿發送、訂閱 ProactiveMessageEvent、回覆時發佈 UserRepliedEvent）
    │       └── router.py       # /api/v1/channels/discord/*
    ├── integrations/           # (Phase 2A — M10 / M12 升級) 外部日曆與任務雙向整合層（純 httpx 非同步）
    │   └── google/
    │       ├── schemas.py      # Google 設定（含雙向開關與拉取間隔）、連線狀態與雙向同步統計模型
    │       ├── oauth_base.py   # OAuth 基礎配置與遮罩防覆寫保護
    │       ├── oauth.py        # OAuth 2.0 授權網址、CSRF state 校驗、Callback 換 Token、Fernet 加密
    │       ├── token_refresh.py# Access Token 到期前 60 秒自動 Refresh
    │       ├── calendar_client.py # Google Calendar API v3 非同步封裝（upsert/delete + syncToken 增量拉取與 410 重置）
    │       ├── tasks_client.py # Google Tasks API v1 非同步封裝（upsert/delete + updatedMin 含已完成/已刪除拉取）
    │       ├── sync_handlers.py# 獨立短連線 EventBus 推送處理器
    │       ├── sync_service.py # 單向推送邏輯與雙向全量同步協調（含 asyncio.Lock 防併發衝突）
    │       ├── pull_service.py # (M12 新增) 增量拉取 Google Calendar & Tasks、etag 比對與防迴圈本地寫入
    │       ├── scheduler.py    # (M12 新增) APScheduler 週期性雙向拉取排程註冊與動態重載
    │       └── router.py       # /api/v1/integrations/google/*（OAuth Callback 採 302 Redirect 回前端，零 HTML）
    ├── agent/
    │   ├── loop.py             # 受控對話迴圈（正確 DESC->reversed 滑動歷史視窗、孤兒 tool 保護、單輪多筆草稿、發佈 UserRepliedEvent）
    │   ├── conversations.py    # 歷史會話封存/隱藏、改名與刪除（100% 保護 L1 記憶）
    │   ├── tool_definitions.py # 工具 Schema 定義（含排程修改/勾選/刪除、日記、週習慣、L1 刪除）
    │   ├── tools.py            # 工具執行派發註冊表
    │   ├── schedule_tools.py   # (M12 新增) list_schedules 擴充、update_schedule、complete_schedule、delete_schedule 工具實作
    │   ├── profile_tools.py    # L1 長期用戶偏好寫入（save_user_preference）與精準刪除（delete_user_preference）
    │   ├── habit_tools.py      # list_habits、create_habit（含 frequency_type, target_per_week, end_date）與 log_habit 工具實作
    │   ├── diary_tools.py      # write_diary 與 search_diary 工具實作（依 feature_diary_enabled 生效）
    │   ├── persona.py          # Markdown 人設完整 CRUD、語言自適應、初次對話提示與 Firefly 上下文注入
    │   ├── memory.py           # L1 用戶畫像 CRUD（含 PATCH/DELETE 防汙染）+ FTS5/LIKE 全文檢索；預留 L2 VectorRetriever (M11B)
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
- **路徑 B（`provider_mode = "litellm"`，選配）**：獨立列於 `backend/requirements-optional.txt`，程式內以延遲 `import litellm` 載入，未安裝時預設環境可零報錯啟動。
- **本機端點免金鑰放行**：當 `base_url` 指向 `localhost`、`127.0.0.1`、`::1` 或 `host.docker.internal` 時，若 `api_key` 為空，後端自動填入佔位字串（如 `"local-no-key"`），**嚴禁誤報 `LLM API key is not configured`**。
- **表單即時探測（Inline Probe）**：`POST /api/v1/settings/test-llm` 與 `POST /api/v1/settings/providers/fetch-models` 皆接受請求 body 直接傳入當下表單值（傳入遮罩值或省略才回退讀取 SQLite）。
- **命名供應商與模型探測**：支援命名多供應商切換、`GET {base_url}/models` 探測與 LiteLLM `config.yaml` 安全匯入。
- **選配背景 Worker 路由**：`llm/factory.py` 提供 `get_llm_client_for_provider(provider_id: int | None)`；當 `proactive`（定時陪伴、到點提醒人設化）或 `reports`（月度總結敘事生成）執行背景任務時，優先使用 `app_settings["worker_provider_id"]` 指定之輕量／本機供應商（未設定或已刪除則平滑回退主供應商）。

### 2.3 Firefly III 雙軌保護、多幣別、標籤與兩階段確認適配器（`finance/`）

- **零侵入原則與 80/20 邊界**：僅呼叫 Firefly III 官方 `/api/v1/` 端點（使用 `Authorization: Bearer <PAT>` 與 `Accept: application/json`）。**嚴禁由 Agent 自動建立 Firefly 帳戶或幣別**：
  - `GET /api/v1/about`、`GET /api/v1/accounts?type=asset`、`GET /api/v1/currencies`
  - `GET /api/v1/categories`（分頁完整拉取）、`GET /api/v1/tags`（分頁完整拉取；無標籤回傳 `[]`）
  - `POST /api/v1/transactions`（支援 `withdrawal`、`deposit`、`transfer` 與選配 `tags`；`withdrawal` 留空 `destination_name` 時省略該鍵交由 Firefly 套用 `Cash account`）
  - `GET /api/v1/transactions?start=YYYY-MM-DD&end=YYYY-MM-DD&type=...`（近期日常清單上限 `today + 30 days` 並過濾 `opening balance`）
  - `DELETE /api/v1/transactions/{id}`、`GET /api/v1/budgets`、`/api/v1/available-budgets`
- **多幣別防呆統計、帳戶原生幣別繼承與兩階段確認（HITL）**：
  - 嚴禁跨幣別混加（含月度報表 `reports/aggregator.py` 一樣嚴格依幣別分組）。
  - Agent 呼叫 `propose_transaction` 未指定幣別時，後端自動繼承所選資產帳戶之 `currency_code`；支援單輪多筆草稿與 `conversation_id` 隔離。
  - 上游 Firefly `422` 與 `503` 明確分流；Firefly 離線時絕不阻斷主服務或月報生成。

### 2.4 Agent 短期記憶滑動視窗、語言自適應、人設 CRUD 與 L1 偏好管理

- **短期記憶滑動視窗鐵律（M11.1）**：載入對話歷史時必須以 `ORDER BY id DESC LIMIT 40` 取得**最新**訊息再反轉為時間正序，並自動剔除視窗開頭因截斷產生的孤兒 `role == "tool"` 訊息，確保對話永不凍結在早期訊息。
- **語言自適應與人設生命週期**：預設人設跟隨使用者輸入語言回覆；提供人設完整新增／編輯／切換／刪除（禁止刪最後一筆）與初次對話提示。
- **L1 偏好管理**：提供 `save_user_preference` 與 `delete_user_preference` 雙工具，及前端「L1 畫像」面板行內編輯（`PATCH`）與刪除（`DELETE`）。

---

## 3. SQLite 單一核心資料庫設計

所有 W.A.S.A.T. 自有資料集中儲存於單一 SQLite 檔案（預設 `data/wasat.db`），啟動時強制執行：
- `PRAGMA journal_mode=WAL;`
- `PRAGMA foreign_keys=ON;`
- `PRAGMA busy_timeout=5000;`

### 3.1 核心資料表（Phase 1 + M7–M12）

| 資料表 | 用途 | 關鍵欄位 |
| :--- | :--- | :--- |
| `app_settings` | 系統與全域設定（含功能模組開關：`feature_habits_enabled`、`feature_proactive_enabled`、`feature_reviews_enabled`、`feature_diary_enabled`；主動陪伴與 Worker 設定；Discord 設定；Google OAuth 與雙向同步設定：**`google_bidirectional_enabled`、`google_pull_interval_minutes`、`google_calendar_sync_token`、`google_tasks_last_pulled_at`**） | `key` (PK), `value` (TEXT), `is_secret` (BOOL, 加密存放), `updated_at` |
| `llm_providers` | 命名 LLM 供應商設定檔 | `id` (PK), `name` (UNIQUE), `provider_mode`, `base_url`, `api_key_encrypted`, `default_model`, `cached_models_json`, `is_active`, `created_at`, `updated_at` |
| `personas` | 人設 Markdown（支援完整 CRUD） | `id` (PK), `name`, `content_md`, `is_active`, `updated_at` |
| `conversations` | 對話執行緒 | `id` (PK), `title`, `channel` (`web`/`discord`/`cubic`), `is_archived` (INT DEFAULT 0), `created_at`, `updated_at` |
| `messages` | 對話訊息與工具紀錄 | `id` (PK), `conversation_id` (FK), `role`, `content`, `tool_calls_json`, `created_at` |
| `messages_fts` | **FTS5 全文檢索虛擬表** | 以 Trigger 與 `messages.content` 同步（`trigram` tokenizer；1–2 字 CJK 自動降級 `LIKE`） |
| `user_profile_facts` | 長期用戶畫像（帶變更歷史，支援行內編輯與刪除） | `id` (PK), `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id` (NULLABLE), `updated_at` |
| `schedule_items` | 排程、待辦、提醒與時間線事件（與 Google Calendar & Tasks 雙向同步） | `id` (PK), `kind` (`schedule`/`todo`/`reminder`), `title`, `description`, `category`, `start_at`, `end_at`, `status` (`pending`/`done`/`cancelled`), `remind_at`, `max_delay_hours`, `notified_at`, `created_at` |
| `pomodoro_sessions` | 番茄鐘紀錄（同步寫入時間線） | `id` (PK), `task_title`, `duration_sec`, `elapsed_sec`, `status`, `started_at`, `ended_at` |
| `transaction_drafts` | 記帳待確認草稿（HITL，Web 與 Discord 共用） | `id` (PK), `conversation_id` (NULLABLE), `title`, `amount`, `currency`, `tx_type`, `source_name`, `destination_name`, `category`, `tags_json`, `tx_date`, `status`, `firefly_tx_id`, `created_at`, `updated_at` |
| `habits` | 習慣追蹤定義（支援每日與每週彈性目標及截止日） | `id` (PK), `name` (UNIQUE), `icon`, `color`, `unit`, `target_per_day` (INT DEFAULT 1), `frequency_type` (`daily`\|`weekly`, DEFAULT `'daily'`), `target_per_week` (INT NULL), `end_date` (`YYYY-MM-DD` NULL), `archived` (INT DEFAULT 0), `created_at` |
| `habit_logs` | 每日習慣打卡紀錄 | `id` (PK), `habit_id` (FK → `habits.id` ON DELETE CASCADE), `log_date` (`YYYY-MM-DD`, 當地時區), `count`, `note`, `created_at` |
| `proactive_rules` | 人設主動陪伴與定期回顧規則 | `id` (PK), `name`, `rule_type`, `trigger_type`, `interval_minutes`, `time_of_day`, `day_of_week`, `day_of_month`, `cron_expr`, `prompt_hint`, `enabled`, `last_triggered_at`, `created_at`, `updated_at` |
| `external_sync_links` | **外部日曆與任務雙向映射表（M10 建立、M12 雙向複用）** | `id` (PK), `entity_type` (`schedule_item`/`habit`), `local_item_id`, `provider` (`google_calendar`/`google_tasks`), `external_id`, `external_etag`, `last_synced_at`, `UNIQUE(entity_type, local_item_id, provider)`（M12 補索引 `idx_ext_sync_provider_ext_id(provider, external_id)` 加速反向查找） |
| `diary_entries` | 可選輕量日記表 | `id` (PK), `entry_date`, `title`, `mood`, `content`, `tags_json`, `source`, `created_at`, `updated_at` |
| `diary_fts` | 日記 FTS5 全文檢索虛擬表 | 以 Trigger 與 `diary_entries(title, content)` 同步（1–2 字 CJK 自動降級 `LIKE`） |
| `monthly_reports` | 月度自動總結報表快照 | `id` (PK), `report_month` (`YYYY-MM`, UNIQUE), `metrics_json`, `summary_md`, `generated_at`, `pushed_at` |

> **後續 Phase 2A 預留表（M11B）**：`memory_embeddings`（`sqlite-vec` 選配語意記憶表）。

---

## 4. API 與 WebSocket 契約規範（Contracts）

### 4.1 REST API 端點總覽（前綴 `/api/v1`）

| 模組 | 方法與路徑 | 功能說明 |
| :--- | :--- | :--- |
| **Health** | `GET /health` | 服務健康狀態、`env`（`development`/`production`）、脫敏 `firefly_target`、Firefly 連線狀態、已連線終端數量 |
| **Settings** | `GET /settings` / `PUT /settings` | 讀取（API Key 遮罩）與更新 LLM / Firefly / 時區 / 使用者稱呼 / 功能模組開關（含 `feature_diary_enabled`） |
| **Settings** | `POST /settings/test-llm` / `POST /settings/test-firefly` | 測試連通性（`test-llm` 支援直接帶入未儲存表單欄位與本機免 Key） |
| **LLM Providers** | `GET/POST /settings/providers` · `PUT/DELETE /settings/providers/{id}` · `POST /settings/providers/{id}/activate`<br>`POST /settings/providers/fetch-models` · `POST /settings/providers/import-litellm-yaml` | 命名供應商 CRUD、切換啟用、`/v1/models` 探測與 LiteLLM YAML 安全匯入 |
| **Finance** | `GET /finance/options` · `GET /finance/summary?range=today\|month&currency=`<br>`POST /finance/transactions` · `GET /finance/transactions/recent?limit=10` · `DELETE /finance/transactions/{tx_id}` | 帳戶/幣別/分類/標籤選項、依幣別摘要、手動記帳、近期交易查詢與一鍵刪帳 |
| **Finance Drafts** | `GET /finance/drafts?status=pending&conversation_id=` · `POST /finance/drafts`<br>`POST /finance/drafts/{id}/confirm` · `POST /finance/drafts/{id}/cancel` | 指定會話待確認草稿、建立草稿（含幣別繼承與 `tags`）、確認覆寫寫入 Firefly 或取消 |
| **Agent** | `POST /agent/chat`<br>`GET /agent/conversations?include_archived=false` · `GET/PATCH/DELETE /agent/conversations/{id}`<br>`GET/POST /agent/personas` · `PUT/DELETE /agent/personas/{id}`<br>`GET /agent/memory/profile` · `PATCH/DELETE /agent/memory/profile/{id}` · `GET /agent/memory/search?q=` | SSE 對話串流（單輪多草稿、最新滑動視窗）、會話管理、人設 CRUD、L1 畫像編輯刪除與 FTS5/LIKE 檢索 |
| **Scheduler** | `GET/POST/PATCH/DELETE /scheduler/items`<br>`GET /timeline?view=day\|week\|month&date=YYYY-MM-DD`<br>`POST /scheduler/pomodoro/start\|pause\|resume\|stop` · `GET /scheduler/pomodoro/current` | 排程/待辦/提醒 CRUD（附唯讀 `synced_providers`，支援 `emit_event` 防迴圈）、時間線聚合與番茄鐘控制 |
| **Habits** | `GET/POST /habits` · `PATCH/DELETE /habits/{id}`<br>`POST /habits/{id}/log` · `DELETE /habits/logs/{log_id}` · `GET /habits/heatmap?days=365&habit_id=` | 支援 `daily` 與 `weekly` 彈性目標及 `end_date`；回傳 `week_count`、`streak_unit` 與 365 天熱力圖 |
| **Diary** | `GET /diary?month=YYYY-MM&q=&mood=` · `POST /diary` · `GET/PATCH/DELETE /diary/{id}` | 日記月份列表、關鍵字/心情篩選與完整 CRUD |
| **Reports** | `GET /reports/monthly` · `GET /reports/monthly/{month}` · `POST /reports/monthly/{month}/generate` | 歷史月報清單、查詢指定月份報表與即時重算 |
| **Proactive** | `GET/PUT /proactive/config` · `GET/POST /proactive/rules` · `PATCH/DELETE /proactive/rules/{id}` · `POST /proactive/rules/{id}/trigger` | 主動陪伴全域設定、日/週/月陪伴與回顧規則 CRUD 與試跑端點 |
| **Discord** | `GET /channels/discord/status` · `PUT /channels/discord/config`<br>`POST /channels/discord/start` · `POST /channels/discord/stop` · `POST /channels/discord/test-notify` | Discord Bot 執行狀態、加密設定、免重啟即時開關與測試推播 |
| **Google Sync (M10/M12)** | `GET /integrations/google/status` · `PUT /integrations/google/config`<br>`GET /integrations/google/auth-url?redirect_uri=` · `GET /integrations/google/callback`<br>`POST /integrations/google/disconnect`<br>`POST /integrations/google/sync-now?direction=both\|push\|pull` | Google OAuth 2.0 授權、中斷連結、雙向同步開關與拉取間隔設定，以及手動即時推送／拉取／雙向同步 |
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

#### E. 即時同步與防重複彈窗規範（v2.3 強化）

1. **IDLE 時鐘與下一日程自動刷新**：後端 `cubic_gateway/hub.py` 每 10 秒檢查變動並廣播，前端 `IdleView.tsx` 補上本地每秒刷新備援。
2. **番茄鐘 1 秒即時倒數同步**：後端 `scheduler/pomodoro.py` 每 1 秒透過 `EventBus` 發佈 `PomodoroUpdatedEvent` 同步至 Cubic 與 `TimelinePage`。
3. **瞬態狀態 TTL 後端歸位 ＋ 跨通道回覆自動清除（v2.3 新增）**：
   - 當後端推播具 `ttl_sec > 0` 的 `AGENT_NOTIFY` 或 `FINANCE_POPUP` 後，若超過 `ttl_sec` 未有新事件，後端 `cubic_gateway/hub.py` 主動將當前狀態歸位為 `IDLE` 並廣播，避免新連線或切頁重複收到過期彈窗。
   - 當使用者於 **Discord 或 Web 任意通道回覆 Agent**，發佈 `UserRepliedEvent`；`cubic_gateway/hub.py` 收到後若當前狀態為 `AGENT_NOTIFY`，立即切換回 `IDLE` 並廣播。
   - 前端 `useCubicStore` 同步維護 `dismissedNotifyTimestamp`（已關閉、已點擊或已過期的通知時間戳），切換頁面時**絕不重複彈出已處理的舊 `ProactiveToast`**。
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
│   ├── agent.ts                    # 對話 SSE 串流、會話封存/刪除、人設 CRUD、L1 記憶編輯刪除 API
│   ├── scheduler.ts                # 排程、時間線（含 synced_providers）與番茄鐘 API
│   ├── habits.ts                   # 習慣 CRUD（含每日/每週目標與 end_date）、打卡與熱力圖 API
│   ├── diary.ts                    # 日記清單、篩選與 CRUD API
│   ├── reports.ts                  # 月度報表查詢與即時產生 API
│   ├── proactive.ts                # 主動陪伴設定、規則 CRUD 與立即試跑 API
│   ├── discord.ts                  # Discord Bot 狀態、設定、即時啟停與測試推播 API
│   ├── google.ts                   # (M12 升級) Google OAuth 授權、雙向開關、拉取間隔與立即雙向同步 API
│   ├── settings.ts                 # 全域設定、功能模組開關（含 feature_diary_enabled）、命名 LLM 供應商 API
│   └── cubicWs.ts                  # /ws/cubic WebSocket Client（含指數退避重連與 30s 心跳）
├── stores/
│   ├── useCubicStore.ts            # 虛擬終端即時狀態、全域連線狀態、TTL 倒數與 dismissedNotifyTimestamp 去重
│   └── useAppStore.ts              # 系統設定狀態、主題、appEnv (DEV/PROD) 與功能模組開關狀態
├── components/
│   ├── layout/                     # Navbar, StatusBadges, ProactiveToast (防切頁重彈)
│   ├── finance/                    # QuickExpenseForm, TagSelector, CategoryDonutCard, RecentTransactionsCard
│   ├── agent/                      # AgentChatArea, AgentDiarySection, ChatMessageBubble, ConversationSidebar, AgentChatInput, DraftConfirmCard, AgentMemoryPanel, ProfileFactCard, PersonaEditorModal
│   ├── diary/                      # DiarySidebar, DiaryWorkspace
│   ├── timeline/                   # TimelineCharts, TimelineTodoList (顯示 Google 同步徽章)
│   ├── reports/                    # MonthlyReportView, ReportMetricsCards
│   ├── habits/                     # HabitHeatmap, HabitCard（每日/週雙模式）, HabitFormModal
│   ├── settings/                   # DismissibleNoticeBanner, LlmProviderPanel, FeatureModulesPanel, ProactiveCompanionPanel, DiscordChannelPanel, GoogleSyncPanel + GoogleSyncConfigFields + GoogleSyncActions (雙向開關與間隔), CubicSimulatorCard
│   └── virtual-cubic/              # 68×46mm (aspect-[68/46]) 虛擬 HoloCubic 模擬器
└── pages/
    ├── DashboardPage.tsx           # 總覽：多幣別切換 + 快速記帳 + 近期交易 + Firefly 連結 + VirtualCubic
    ├── AgentPage.tsx               # 左側支援「💬 對話 / 📓 日記」切換、聊天室與記憶面板
    ├── TimelinePage.tsx            # 支援「📅 時間線與番茄鐘 / 📊 月度總結報表」子分頁切換
    ├── HabitsPage.tsx              # 每日與每週彈性習慣分組統計、打卡卡片與 52 週 GitHub 熱力圖
    └── SettingsPage.tsx            # 功能模組開關、LLM 供應商、主動陪伴、Discord Bot、Google 雙向同步、Firefly 與終端測試
```

### 5.2 多語系（i18n）輕量策略（防 Token 浪費原則）

- **不自製 `scan_i18n.py` 掃描腳本**。
- **前後端職責分離**：後端 API 欄位與錯誤碼維持英文、使用者資料支援 UTF-8；前端待 Phase 2A 核心穩定後視額度於選配 M13 導入 `react-i18next`。

---

## 6. 基礎設施與部署架構（`infra/`）

### 6.1 兩種 Compose 檔案的明確分工與輕重選配套件支援

1. **`infra/docker-compose.dev.yml`（開發期專用）**：僅啟動隔離 `wasat-firefly-dev`（Port `18080`）與獨立資料庫，不碰宿主機真實 `firefly-iii`。
2. **`infra/docker-compose.yml`（正式自用與開源發佈，v0.5.0+）**：
   - 輕重分離（方案 A）：輕量 `discord.py>=2.4.0` 與 `httpx` 列於核心 `requirements.txt` 開箱即用；重型選配（`litellm`、未來 `sqlite-vec`）隔離於 `requirements-optional.txt` 並由 `INSTALL_OPTIONAL: ${INSTALL_OPTIONAL:-false}` 控制。
   - `wasat-backend` 僅 `expose: ["8000"]` 不佔用宿主機 Port `8000`；`wasat-frontend` 透過 Nginx 代理 `/api` 與 `/ws` 至後端（Port `3000`）；支援 `extra_hosts: ["host.docker.internal:host-gateway"]` 與 `--profile with-firefly`。

### 6.2 跨平台路徑與環境變數規範

- Python 一律使用 `pathlib.Path`，嚴禁硬編碼反斜線 `\` 或磁碟機代號。
- 敏感憑證僅存於 `.env` 或 SQLite Fernet 加密欄位，回傳前端一律遮罩；前端表單禁止預填遮罩值覆蓋既有密鑰。

---

## 7. Phase 2A 擴充契約（M7–M11.1 已完成；v2.3 詳定 M12，預留 M11B）

為確保 Phase 2A 維持低耦合與零重寫，所有新模組皆以增量外掛形式對接現有 `EventBus` 與 SQLite：

### 7.1 Milestone 7–11.1（已完成）
- **M7**：習慣追蹤熱力圖（`habits/`、`HabitsPage`）。
- **M8 / 8.1**：人設主動陪伴引擎（`proactive/`）、功能開關、人設 CRUD、Optimistic UI + Markdown + DEV 分流、Firefly 分頁分類/選配 Tags/預設 `Cash account`、L1 畫像編輯刪除。
- **M9 / 9.1**：Discord Bot 通道（6 顆零 Token 指令含 `/help`、即時開關、單輪多筆草稿與會話隔離、帳戶原生幣別繼承、警告前置鎖定、習慣 `end_date` 與 `create_habit`）。
- **M10 / 10.1**：排程提醒人設化寫入主對話串並推播全通道、Google Calendar & Tasks 純 `httpx` 單向推送、新對話不黏舊會話與 OAuth Secret 防遮罩覆寫修復。
- **M11A / M11.1**：Agent 排程自動觸發 Google 推送與 `synced_providers` 觀測、設定頁可勾選隱藏教學提示、週目標習慣（ISO 週連勝）、可選輕量日記（內嵌於 `AgentPage`）、月度自動總結報表（內嵌於 `TimelinePage`，每月 1 號 09:00 ＋ Docker 晚開自動補跑），以及 Agent 短期記憶 `DESC->reversed` 滑動視窗修復。

### 7.2 Milestone 12 — 跨通道通知消音 ＋ Agent 任務/行程全控 ＋ Google Calendar & Tasks 雙向同步（本次執行）

#### A. 修復 Web 通知切頁重複彈窗與跨通道回覆自動消音
1. **後端事件清除與 TTL 自動歸位**：
   - `core/events.py` 新增 `UserRepliedEvent(channel, conversation_id)`；當使用者於 Web 聊天室（`agent/loop.py`）或 Discord（`channels/discord/manager.py`）發送訊息時發佈此事件。
   - `cubic_gateway/hub.py` 訂閱 `UserRepliedEvent`：若目前處於 `AGENT_NOTIFY` 狀態，立即切回 `IDLE` 並廣播給所有連線終端（包含 Web 與 HoloCubic）。
   - `cubic_gateway/hub.py` 於推播 `ttl_sec > 0` 瞬態封包（如 `AGENT_NOTIFY`）時，記錄過期時間並在到期後自動歸位 `IDLE`，避免後續新連線或切頁重拿過期通知。
2. **前端時間戳去重（`useCubicStore.ts` & `ProactiveToast.tsx`）**：
   - `useCubicStore` 記錄 `dismissedNotifyTimestamp`（同步持久化至 `sessionStorage`）；當使用者按關閉 `×`、點擊「前往回覆」、收到 `IDLE` 狀態或 Toast 超過 `ttl_sec` 自動淡出後，記錄該通知 `timestamp`，切換任何頁面絕不再重彈同一則通知。

#### B. Agent 全權操作排程與 Google 任務／日曆（`backend/app/agent/schedule_tools.py`）
1. **擴充查詢與補齊修改／勾選／刪除工具**：
   - `list_schedules`：支援選配查詢範圍 `start_date`、`end_date`、`kind`（`schedule` / `todo` / `reminder`）與 `include_completed`（預設 `False`），回傳 `id`、`title`、`kind`、`status`、`start_at`、`end_at`、`synced_providers`，讓 Agent 能看清手機端剛同步進來的 Google 日曆行程與 Google Tasks。
   - `update_schedule(item_id, title?, description?, start_at?, end_at?, remind_at?, status?)`：透過 `scheduler/service.py` 更新項目，自動透過 `EventBus` 推送更新至 Google Calendar Event 或 Google Task。
   - `complete_schedule(item_id, completed=True)`：將指定任務／提醒／行程標記為 `done`（或 `pending` 取消勾選），透過 `scheduler/service.py` 自動勾選或取消勾選 Google Tasks 上的對應項目。
   - `delete_schedule(item_id)`：刪除指定排程或任務，透過 `scheduler/service.py` 發佈 `ScheduleDeletedEvent` 同步刪除 Google Calendar Event 或 Google Task。
2. **自然語言完整閉環**：無論在 Discord 或 Web 說「把『打掃宿舍』勾選完成」、「把明天 10 點開會改到下午 2 點」或「刪除週五的某項任務」，Agent 皆先查 `item_id` 再呼叫對應工具，並立即雙向反映至 Google 日曆與 Tasks。

#### C. Google Calendar & Tasks 雙向增量同步（`backend/app/integrations/google/`）
1. **防同步迴圈鐵律（Anti-Loop）**：
   - `scheduler/service.py` 的建立、更新、刪除函式補上選配旗標 `emit_event: bool = True`。正常 API 與 Agent 呼叫一律維持 `True`；`pull_service.py` 從 Google 拉回異動寫入本地 SQLite 時**強制傳入 `emit_event=False`**，杜絕 Pull → EventBus → Push 無限迴圈。
   - `pull_service.py` 與 `sync_service.py` 共用模組級 `asyncio.Lock` 防止定時任務與手動同步同時併發寫入。
   - `external_sync_links` 補索引 `idx_ext_sync_provider_ext_id(provider, external_id)` 加速反向查找。
2. **Google Calendar 增量拉取（`syncToken` + `410` 自動回復）**：
   - 首次拉取（無 `google_calendar_sync_token`）抓取 `now - 7 天` 至 `now + 90 天` 視窗（`singleEvents=true`）並儲存 `nextSyncToken`。
   - 後續以 `syncToken` 增量拉取；若 Google 回傳 `410 Gone`（token 過期），自動清空 `sync_token` 並降級為重新抓取視窗。
   - 比對 `external_etag` 跳過未變更事件；遠端 `status == "cancelled"` 時同步移除本地對應項目與映射；新增或異動則以 `emit_event=False` 寫入本地 `schedule_items(kind="schedule")` 並更新 `external_etag`。
3. **Google Tasks 增量拉取（`updatedMin` + 已完成／已刪除狀態同步）**：
   - 呼叫 `GET /tasks/v1/lists/{tasklist_id}/tasks?showCompleted=true&showHidden=true&showDeleted=true`（帶選配 `updatedMin`）。
   - 比對 `external_etag` 跳過未變更項目；若該 Task 映射為 `entity_type == "habit"`（帶截止日習慣），僅更新 `external_etag` 或於遠端刪除時清除映射，絕不重複建立成 `schedule_item`；若為一般任務，同步勾選狀態（`completed` ↔ `done`、`needsAction` ↔ `pending`）、標題、備註、到期日與刪除。
4. **定時排程與手動雙向觸發**：
   - `integrations/google/scheduler.py` 於 `APScheduler` 註冊週期性雙向拉取任務（預設每 `10` 分鐘，可於設定頁調整 `5 / 10 / 15 / 30` 分鐘，且透過 `google_bidirectional_enabled` 獨立開關；每次執行自開獨立短連線）。
   - `POST /api/v1/integrations/google/sync-now?direction=both|push|pull`（預設 `both`）先推送本地未同步異動再拉取 Google 最新變更，回傳向後相容之推送與拉取統計。

### 7.3 後續排程（M11B）
- **M11B — 選配 `sqlite-vec` 語意記憶外掛（推薦 `gemini-4-hydrogen`）**：獨立列於 `requirements-optional.txt`，零本地 PyTorch（純 `httpx` 呼叫 OpenAI 相容 `/embeddings` 端點），與 FTS5 採 Hybrid 混合召回，未安裝時 100% 平滑降級。