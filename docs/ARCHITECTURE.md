# W.A.S.A.T. 系統架構設計書（Architecture Specification）

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **版本**：v2.6（真正完整無刪減整併版：完整保留 v2.1–v2.5 全部 Phase 1 / Phase 2A / M13A 規格、資料表欄位、REST 查詢參數、`/ws/cubic` 硬上限與前後端完整目錄樹，並完整納入 `v0.8.0` / `v0.8.1` 落地狀態與 Phase 2.5 Milestone 13B-1 / 13B-2 契約）  
> **基準文件**：`docs/PROJECT_BLUEPRINT.md` (v1.3)、`docs/REFERENCE_AUDIT.md`、`docs/PHASE2A_ROADMAP.md`、`docs/M13B_PLAN.md`  
> **適用對象**：開發者、開源貢獻者，以及協作 AI（OpenClaw / Antigravity）

---

## 1. 架構總覽與模組依賴規則

W.A.S.A.T. 採用 **「模組化單體後端（Modular Monolith）＋ 內部事件匯流排（EventBus）＋ 純 SPA 前端 ＋ 反向 WebSocket 硬體閘道」** 架構。這能在保持單一專案好部署的同時，徹底杜絕跨模組循環依賴與義大利麵程式碼。

### 1.1 端到端資料流圖

```text
[Web Dashboard / Notification Center]  [(P2A/2.5) Discord Bot]    [(P2A) Google Cal/Tasks]   [(P2B) HoloCubic HW]
       | HTTP REST / SSE / WS          | #chat / #notify / React     ^  v HTTPS REST (OAuth)     | LAN WebSocket
=======v===============================v=============================|==|========================v=============
                          FastAPI Application (backend/app)
  +---------------------------------------------------------------------------------------------------+
  |  API Routers (REST + SSE + /ws/cubic) — 僅負責驗證請求與序列化回傳                                   |
  +----------+-----------------------+-------------------------+--------------------------------------+
             |                       |                         |
             v                       v                         v
     +---------------+      +-----------------+      +-------------------+
     | agent/        |      | scheduler/      |      | finance/          |
     | - Loop & Tool |----->| - APScheduler   |      | - Firefly Adapter |---> Firefly III
     | - Bubbles     |----->| - Pomodoro Tick |      | - Draft & Confirm |     (REST API)
     | - Daily Main  |      | - Timeline CRUD |      +---------+---------+
     | - 5-Layer Mem |----->| diary/ habits/  |                |
     |   + Hybrid L2 |----->| notifications/  |                |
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
                            | - Ack -> IDLE| | memory_     | | - Pull (APScheduler)|
                            |              | | consolid.   | +---------------------+
                            |              | | discord/    |
                            +--------------+ +-------------+
```

### 1.2 嚴格模組依賴矩陣（防循環引用）

| 模組 | 允許依賴的內部模組 | 嚴格禁止依賴 |
| :--- | :--- | :--- |
| `core/` | 無（最底層基礎設施） | 禁止 import 任何業務模組 |
| `llm/` | `core/`（含 `embedding_client.py` 呼叫 OpenAI 相容 `/embeddings`） | `agent/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `notifications/` (P2.5) | `core/`（可向 `EventBus` 發佈 `NotificationAckedEvent`） | `agent/`, `llm/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `memory_consolidation/` |
| `finance/` | `core/`（可向 `EventBus` 發佈 `TransactionRecordedEvent`） | `agent/`, `cubic_gateway/`, `scheduler/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `scheduler/` | `core/`（可向 `EventBus` 發佈排程與番茄鐘事件） | `agent/`, `cubic_gateway/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `habits/` (P2A) | `core/`（可向 `EventBus` 發佈習慣事件） | `agent/`, `cubic_gateway/`, `llm/`, `finance/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `diary/` (P2A) | `core/`（新增/更新/刪除日記時向 `EventBus` 發佈 `MemoryIndexRequestedEvent` / `MemoryDeleteRequestedEvent`）、`llm/`（`feedback.py` 呼叫 Worker 生成獨立頁邊批註，絕不 import `agent/`） | `agent/`, `cubic_gateway/`, `finance/`, `scheduler/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `agent/` | `core/`（發佈 `UserRepliedEvent` 與訂閱向量索引事件）、`llm/`、`finance/`（透過 Tool）、`scheduler/`（透過 Tool）、`habits/`（透過 Tool）、`diary/`（透過 Tool）、`notifications/`（透過工具與唯讀待處理通知摘要） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/`（通知與外部同步一律透過 `EventBus` 發佈） |
| `proactive/` (P2A) | `core/`（訂閱 `ReminderTriggeredEvent`）、`llm/`、`agent/`（讀取人設、畫像與 L1 靜默規則）、`notifications/`（寫入獨立通知表，不污染對話串）、`scheduler/`（含進行中行程與番茄鐘守衛）、`habits/`（讀取今日未完成習慣）、`finance/`（唯讀）、`diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/`（一律透過 `EventBus` 推播） |
| `reports/` (P2A) | `core/`（發佈 `ProactiveMessageEvent`）、`llm/`、`agent/`（讀取人設與畫像）、`notifications/`、`finance/`（唯讀）、`scheduler/`（唯讀）、`habits/`（唯讀）、`diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `memory_consolidation/` |
| `memory_consolidation/` (P2.5 — M13B) | `core/`（發佈向量索引/刪除事件）、`llm/`（背景 Worker）、`agent/`（唯讀人設/畫像/對話與寫入 L1 候選）、`diary/`、`notifications/`、`scheduler/`、`habits/`、`finance/`（唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `proactive/`, `reports/` |
| `cubic_gateway/` | `core/`（訂閱 `EventBus`，含 `UserRepliedEvent` 與 `NotificationAckedEvent` 自動歸位 `IDLE`） | `agent/`, `llm/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `integrations/` (P2A) | `core/`（訂閱 `EventBus`）、`scheduler/`（拉取寫入時傳 `emit_event=False` 防迴圈）、`habits/`（唯讀帶截止日習慣） | `agent/`, `llm/`, `cubic_gateway/`, `channels/`, `proactive/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `channels/` (P2A) | `core/`（訂閱 `EventBus`、發佈 `UserRepliedEvent`）、`agent/`、`scheduler/`、`finance/`、`habits/`、`notifications/`（Discord Reaction 透過獨立 SQLite 短連線寫入 `interaction_signals`，不依賴 `memory_consolidation/`） | `cubic_gateway/`, `proactive/`, `integrations/`, `reports/`, `memory_consolidation/` |

> **設計核心**：
> 1. **通知與對話完全解耦（M13A）**：日常主動陪伴、排程到點提醒與月報摘要統一寫入獨立模組 **`notifications/`**（`notifications` 資料表），不再塞入 Web 對話串污染歷史會話；Web 端由獨立通知中心與浮動 Toast 直接提供 `[✓ 做了]` / `[✕ 沒做]` 確認。
> 2. **Discord `#notify` 與 `#chat` 職責分離（M13A）**：`#notify` 專職純通知推送與記帳確認卡片（禁止於 `#notify` 觸發 Agent 聊天回話）；`#chat` 專職自然對話（分段氣泡輸出＋自然提及完成時自動核銷對應通知）。
> 3. **Web & Discord 每日共享主對話（M13A）**：Web 與 Discord 預設共用同一串 `channel="main"` 今日主對話；於 Docker 啟動與跨當地 04:00 換日線（且靜置 $\ge 2$ 小時）自動封存昨日對話，並在新串初期自動帶入昨日前情提要，確保畫面清爽又不斷片。
> 4. **零同步迴圈與非阻塞向量索引**：`agent/` 操作排程／習慣一律經由 `service.py` 發佈事件；`integrations/google/pull_service.py` 拉取寫入一律帶 `emit_event=False`；`diary/` 與 `agent/` 寫入向量索引皆透過 `EventBus` 以獨立短連線背景完成。
> 5. **情境靜默守衛零 Token 原則（M13B-1）**：`proactive/context_guard.py` 在呼叫 Worker LLM 之前，直接查 SQLite 進行中行程、番茄鐘狀態、`app_settings` 桌前白名單關鍵字，以及 L1 `user_profile_facts` 的 `category='proactive'` 規則（`desk_work_keywords` / `away_schedule_keywords`）做確定性裁決。
> 6. **使用者明示壓倒一切（`user_explicit > auto_inferred`）**：任何背景 L4 做夢萃取絕不可覆寫使用者親手建立或明確指定的 `user_profile_facts`、`people_entities` 與 `relationship_policies`。
> 7. **安全遺忘兩階段鐵律（M13B-2）**：遺忘計畫須先唯讀盤點並取得使用者明確確認；執行時必先鎖定 `consolidation_lock`、僅依 ID 清理、寫入不可逆雜湊墓碑並驗證檢索已刷新。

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
    │   ├── lifespan.py         # FastAPI Lifespan 啟停管理（DB / 過去行程整理 / 跨日舊對話封存 / Scheduler / Proactive / MonthlyReport / MemoryConsolidation / CubicHub / Discord / GoogleSync / VectorMemory）
    │   ├── config.py           # Pydantic BaseSettings（讀取 .env，全面使用 pathlib.Path）
    │   ├── database.py         # SQLite 連線管理、WAL 模式與平滑遷移
    │   ├── schema_ddl.py       # 集中資料表與 FTS5 DDL 定義（含 notifications、memory_embeddings 與 M13B 五層記憶表）
    │   ├── security.py         # Fernet 對稱加密（資料庫內敏感 API Key / Bot Token / OAuth Token / Embedding Key 加解密與遮罩）
    │   ├── events.py           # 輕量級 Async EventBus（含 UserRepliedEvent、NotificationAckedEvent、MemoryIndexRequestedEvent、MemoryDeleteRequestedEvent）
    │   └── schemas.py          # 共用分頁、錯誤回應模型
    ├── llm/
    │   ├── base.py             # LLMClient 抽象介面與統一 Message/ToolCall 型別
    │   ├── openai_client.py    # 預設路徑：官方 openai AsyncOpenAI SDK（支援本機 Ollama / LiteLLM Proxy 免 Key）
    │   ├── litellm_client.py   # 進階選配：延遲載入 litellm（未安裝時優雅報錯，不影響啟動）
    │   ├── embedding_client.py # (M11B) 純 httpx 非同步呼叫標準 OpenAI 相容 POST {base_url}/embeddings（共用供應商或獨立外部 API，本機免 Key）
    │   ├── discovery.py        # 呼叫 GET {base_url}/models 探測模型清單，並解析 LiteLLM config.yaml
    │   └── factory.py          # 依據設定、啟用中供應商或指定 worker_provider_id 建立 LLMClient 實例
    ├── notifications/          # (Phase 2.5 — M13A 新增) 獨立通知中心與履約統計核心
    │   ├── schemas.py          # NotificationItem, NotificationAckRequest, NotificationStatsResponse
    │   ├── service.py          # 建立通知、惰性過期結算(expired)、確認/關閉(done/dismissed)、模糊核銷與 30 天履約統計
    │   └── router.py           # /api/v1/notifications/*
    ├── finance/
    │   ├── client.py           # Firefly III REST API v1 非同步封裝（分頁分類/標籤查詢、轉帳、刪除、Cash Account 預設與 422/503 分流）
    │   ├── schemas.py          # 交易、草稿確認（含 tags 與 validation_warnings）、帳戶幣別選項與分類摘要模型
    │   ├── drafts.py           # 兩階段記帳草稿 CRUD（含 conversation_id 隔離、帳戶原生幣別繼承與 M13A.1 帳戶幣別後綴正規化）、白名單校驗與取消
    │   ├── transactions.py     # 近期交易查詢（30 天上限、過濾初始餘額）與一鍵刪除錯帳服務
    │   ├── service.py          # 記帳寫入（支出/收入/轉帳）、依幣別統計聚合、發佈事件
    │   └── router.py           # /api/v1/finance/*
    ├── scheduler/
    │   ├── engine.py           # APScheduler AsyncIOScheduler 封裝（由 FastAPI lifespan 單一啟停，統一 UTC 比對，觸發 ReminderTriggeredEvent）
    │   ├── pomodoro.py         # UTC 牆鐘番茄鐘狀態機 + 背景 1 秒非同步 Tick 迴圈，即時透過 EventBus 推播進度
    │   ├── service.py          # 排程、待辦、提醒 CRUD（支援 emit_event=True/False 防迴圈，substr 日期篩選，附 synced_providers，含過期舊行程一次性整理輔助）
    │   ├── timeline.py         # 日/週/月時間線聚合與分類耗時統計（待辦/全天計 0 分鐘防假 1439 分鐘）
    │   ├── schemas.py          # 排程與時間線模型（含 is_all_day 與 max_delay_hours）
    │   └── router.py           # /api/v1/scheduler/* 與 /api/v1/timeline/*
    ├── habits/                 # (Phase 2A) 每日與每週彈性習慣追蹤
    │   ├── schemas.py          # 習慣（含 frequency_type, target_per_week, end_date）、打卡紀錄、Streak 與熱力圖格點模型
    │   ├── streaks.py          # 每日連續天數與每週（ISO 週）連續週數純計算邏輯
    │   ├── enrichment.py       # 習慣進度與連勝彙整輔助
    │   ├── service.py          # 習慣 CRUD（統一發佈 HabitChangedEvent / HabitDeletedEvent）、依時區打卡/撤銷
    │   ├── heatmap.py          # 365 天 0..4 五階強度熱力圖聚合
    │   └── router.py           # /api/v1/habits/*
    ├── diary/                  # (Phase 2A / M13B-1 升級) 輕量個人日記、FTS5 檢索、自動每日草稿與獨立頁邊批註
    │   ├── schemas.py          # 日記建立/更新/列表/搜尋模型（含 mood 列舉、tags 與 agent_feedback）
    │   ├── service.py          # 日記 CRUD（發佈 MemoryIndexRequestedEvent / MemoryDeleteRequestedEvent）、FTS5/LIKE 檢索與心情統計
    │   ├── feedback.py         # (M13B-1 新增) 獨立頁邊批註生成（呼叫 Worker LLM，絕不改寫使用者原文）
    │   └── router.py           # /api/v1/diary/*（含 POST /diary/{id}/feedback）
    ├── reports/                # (Phase 2A) 月度自動總結報表引擎
    │   ├── schemas.py          # 月報結構化指標（多幣別隔離財務、時間線/番茄鐘、每日/週習慣、日記心情）與報表回應模型
    │   ├── aggregator.py       # 跨模組唯讀資料聚合
    │   ├── service.py          # 呼叫背景 Worker LLM 套用人設生成月度總結、持久化至 monthly_reports 與寫入 notifications 推播
    │   ├── scheduler.py        # 每月 1 號 09:00（使用者時區）排程 ＋ Docker 晚開啟動補跑檢查（冪等防重複）
    │   └── router.py           # /api/v1/reports/*
    ├── proactive/              # (Phase 2A / M13A / M13B-1 升級) 主動提醒、到點提醒與情境靜默守衛
    │   ├── schemas.py          # 陪伴規則（支援 interval/daily/weekly/monthly/cron、desk_only）、免打擾、桌前白名單與 Worker 設定模型
    │   ├── prompt_builder.py   # 生活上下文組裝器
    │   ├── context_guard.py    # (M13B-1 新增) 選項 B 桌前行程白名單 ＋ L1 規則聯動 ＋ 番茄鐘靜默守衛
    │   ├── reminders.py        # 訂閱 ReminderTriggeredEvent 轉人設提醒寫入 notifications 並發佈 ProactiveMessageEvent
    │   ├── service.py          # 規則 CRUD、跨午夜免打擾、情境守衛檢查、Worker LLM 生成寫入 notifications 並發佈 ProactiveMessageEvent
    │   ├── scheduler.py        # 將啟用中的 proactive_rules 同步註冊至 APScheduler
    │   └── router.py           # /api/v1/proactive/*
    ├── memory_consolidation/   # (Phase 2.5 — M13B-1/2 新增) L4 夜間做夢覆盤與兩階段安全遺忘引擎
    │   ├── schemas.py          # 整理狀態、簡報、人物、策略與（M13B-2）遺忘計畫模型
    │   ├── signals.py          # interaction_signals 寫入與批次讀取輔助
    │   ├── digest.py           # 每日自動日誌（auto_digest）彙整生成
    │   ├── dreamer.py          # L4 做夢核心：asyncio.Lock、4h 冷卻、快慢雙通道、事實/人物/簡報/相處策略更新
    │   ├── scheduler.py        # 每日當地 03:30 排程 ＋ Docker 啟動補跑檢查
    │   ├── forget_service.py   # (M13B-2 預留) 兩階段安全遺忘管線與不可逆墓碑寫入
    │   └── router.py           # /api/v1/memory/consolidation/*
    ├── channels/               # (Phase 2A / M13A / M13B-1) 外部隨身通訊通道
    │   └── discord/
    │       ├── schemas.py      # Discord 設定、執行狀態與測試推播 Pydantic 模型
    │       ├── config.py       # 讀寫加密 Bot Token、Allowlist User ID、推播/對話頻道與啟用開關
    │       ├── views.py        # Embed 建構器與 HITL 互動按鈕（警告前置鎖定），延遲匯入 discord
    │       ├── commands.py     # 6 顆零 Token Slash Commands (/help, /summary, /habit, /today, /pomo, /new) 與白名單守衛
    │       ├── message_handler.py # (M13A 拆出) 共用每日主對話、#notify 靜默過濾、#chat 分段氣泡發送、記帳草稿卡導流至 #notify、氣泡訊息映射快取
    │       ├── manager.py      # 非同步 Bot 生命週期管理器、EventBus 訂閱推播至 #notify 與 on_raw_reaction_add 寫入 interaction_signals (M13B-1)
    │       └── router.py       # /api/v1/channels/discord/*
    ├── integrations/           # (Phase 2A) Google Calendar & Tasks 雙向同步整合層（純 httpx 非同步）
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
    │   ├── loop.py             # 受控對話迴圈（可選自動語意召回注入、昨日前情提要注入、單輪多草稿、分段氣泡切分與防時間戳回音剝離）
    │   ├── daily_rotation.py   # (M13A) Web/Discord 每日共享主對話（channel="main"）、啟動/04:00 惰性封存輪替與昨日前情提要擷取
    │   ├── bubbles.py          # (M13A) 分段氣泡安全切分器（保護程式碼塊/表格）與防時間戳回音正則剝離
    │   ├── history.py          # 滑動視窗載入（僅為 user 訊息加當地 [MM/DD HH:MM] 前綴防模仿回音、將 ||| 轉換行、孤兒 tool 修剪）
    │   ├── conversations.py    # 歷史會話封存/隱藏、改名與刪除（100% 保護 L1 記憶並同步清理對應向量索引）
    │   ├── tool_definitions.py # 工具 Schema 定義（含 acknowledge_notification、排程全控、日記、週習慣、L1 刪除）
    │   ├── tools.py            # 工具執行派發註冊表
    │   ├── notification_tools.py # (M13A) acknowledge_notification 工具（於 #chat 自然提及已完成時核銷待處理通知）
    │   ├── schedule_tools.py   # list_schedules、update_schedule、complete_schedule、delete_schedule、get_pomodoro_status
    │   ├── profile_tools.py    # L1 長期用戶偏好寫入（save_user_preference）與精準刪除（delete_user_preference）
    │   ├── habit_tools.py      # list_habits、create_habit（含 frequency_type, target_per_week, end_date）與 log_habit
    │   ├── diary_tools.py      # write_diary 與 search_diary 工具實作（依 feature_diary_enabled 生效）
    │   ├── persona.py          # (M13B-1 升級) Markdown 人設 CRUD、分段氣泡語氣規則、即時番茄鐘與待處理通知摘要注入，並精簡注入 memory_brief、relationship_policies 與 people_entities 摘要
    │   ├── memory.py           # L1 用戶畫像 CRUD（含 PATCH/DELETE、僅載入 status='active'）+ 統一搜尋入口（呼叫 hybrid_search）
    │   ├── semantic_config.py  # (M11B) 語意記憶設定讀寫、遮罩防覆寫與引擎狀態偵測（sqlite-vec vs python-cosine）
    │   ├── vector_memory.py    # (M11B) 雙引擎向量索引、EventBus 非阻塞背景寫入/清理、批次補建/重建索引
    │   ├── hybrid_search.py    # (M11B) FTS5/LIKE ＋ 向量餘弦 RRF 混合召回、以及可開關之自動語意召回 Top-3 格式化
    │   ├── semantic_router.py  # (M11B) /api/v1/agent/memory/semantic/* 設定、測試、重建與清空端點
    │   ├── schemas.py          # 對話請求/回應與 SSE 串流事件格式
    │   └── router.py           # /api/v1/agent/*
    ├── cubic_gateway/
    │   ├── protocol.py         # WebSocket 封包 Pydantic 模型（AGENT_NOTIFY 補選填 notification_id，Unicode 截斷）
    │   ├── state_machine.py    # 四態切換引擎（IDLE / FINANCE_POPUP / POMODORO / AGENT_NOTIFY）
    │   ├── idle_context.py     # (M13A) IDLE 未來未結束行程與待處理通知數查詢輔助
    │   ├── hub.py              # 多連線 WS Manager + 背景週期性 IDLE 時鐘刷新 + 瞬態 TTL 自動歸位 + Ack/Reply 自動清除
    │   └── router.py           # /ws/cubic 與 /api/v1/cubic/*
    └── settings/
        ├── providers.py        # 命名 LLM 供應商設定檔 CRUD、切換啟用中供應商與 LiteLLM YAML 匯入
        ├── service.py          # 系統設定讀寫（LLM 設定、功能模組開關含 feature_diary_enabled 與 chat_bubble_split_enabled、時區、Firefly 連線測試）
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
- **表單即時探測（Inline Probe）**：`POST /api/v1/settings/test-llm`、`POST /api/v1/settings/providers/fetch-models` 與 `POST /api/v1/agent/memory/semantic/test` 皆接受請求 body 直接傳入當下表單值（傳入遮罩值或省略才回退讀取 SQLite）。
- **命名供應商與模型探測**：支援命名多供應商切換、`GET {base_url}/models` 探測與 LiteLLM `config.yaml` 安全匯入。
- **選配背景 Worker 路由**：`llm/factory.py` 提供 `get_llm_client_for_provider(provider_id: int | None)`；當 `proactive`（定時陪伴、到點提醒人設化）、`reports`（月度總結敘事生成）、`diary/feedback`（日記頁邊批註）與 **`memory_consolidation`（L4 做夢覆盤）** 執行背景任務時，一律優先使用 `app_settings["worker_provider_id"]` 指定之輕量／本機供應商（如 `wasat-fast`，未設定或已刪除則平滑回退主供應商）。
- **選配 Embedding 客戶端（M11B，`llm/embedding_client.py`）**：
  - 純用既有 `httpx.AsyncClient` 呼叫標準 OpenAI 相容端點 `POST {base_url}/embeddings`，**零本地 PyTorch 依賴**。
  - 支援雙模式來源：① **共用既有命名供應商（`source_mode = "provider"`）**，從 `llm_providers` 讀取既有 `base_url` 與解密 `api_key` 搭配所選模型；② **獨立自訂外部服務（`source_mode = "custom"`）**，讀取獨立的 `embedding_custom_base_url`、`embedding_custom_api_key`（Fernet 加密、遮罩防覆寫、本機免 Key）與 `embedding_model`。

### 2.3 Firefly III 雙軌保護、多幣別、標籤與兩階段確認適配器（`finance/`）

- **零侵入原則與 80/20 邊界**：僅呼叫 Firefly III 官方 `/api/v1/` 端點（使用 `Authorization: Bearer <PAT>` 與 `Accept: application/json`）。**嚴禁由 Agent 自動建立 Firefly 帳戶或幣別**，重度設定留給 Firefly 原生網頁並由 Dashboard 提供快捷深連結：
  - `GET /api/v1/about`、`GET /api/v1/accounts?type=asset`、`GET /api/v1/currencies`
  - `GET /api/v1/categories`（分頁完整拉取）、`GET /api/v1/tags`（分頁完整拉取；無標籤回傳 `[]`）
  - `POST /api/v1/transactions`（支援 `withdrawal`、`deposit`、`transfer` 與選配 `tags`；`withdrawal` 留空 `destination_name` 時省略該鍵交由 Firefly 套用 `Cash account`）
  - `GET /api/v1/transactions?start=YYYY-MM-DD&end=YYYY-MM-DD&type=...`（近期日常清單上限 `today + 30 days` 並過濾 `opening balance`）
  - `DELETE /api/v1/transactions/{id}`、`GET /api/v1/budgets`、`/api/v1/available-budgets`
- **多幣別防呆統計、帳戶原生幣別繼承與兩階段確認（HITL）**：
  - 嚴禁跨幣別混加（含月度報表 `reports/aggregator.py` 一樣嚴格依幣別分組）。
  - Agent 呼叫 `propose_transaction` 未指定幣別時，後端自動繼承所選資產帳戶之 `currency_code`；若小模型連同選項上的幣別後綴一併傳入（如 `"Cash wallet (TWD)"`），`finance/drafts.py` 自動正規化剝除後綴並比對帳戶名稱（M13A.1 `BUG-010` 修復）。
  - 支援單輪多筆草稿與 `conversation_id` 隔離；上游 Firefly `422` 與 `503` 明確分流；Firefly 離線時絕不阻斷主服務或月報生成。

### 2.4 Agent 短期記憶滑動視窗、每日共享主對話、分段氣泡與五層記憶管理

- **短期記憶防回音鐵律（M11.1 / M13A / M13A.1 修正）**：`agent/history.py` 以 `ORDER BY id DESC LIMIT 40` 取得最新訊息反轉正序並修剪孤兒 `tool`；**僅對 `role == "user"` 訊息加上當地 `[MM/DD HH:MM]` 前綴**（禁止加在 `assistant` 訊息上），且於輸出端再執行一次防禦性正則剝離（`strip_echoed_timestamps`）。歷史中的 `|||` 分隔符在回填給 LLM 時轉為換行。
- **Web & Discord 每日共享主對話與跨日無縫延續（M13A）**：
  - 採**當地時區 04:00 換日線**定義「邏輯日」（`logical_date = (local_dt - 4h).date()`），並附 **2 小時靜置保護**（避免熬夜聊到 04:05 被腰斬）。
  - **雙觸發自動封存**：① Docker / 後端啟動時（`lifespan.py`）自動將屬於「前一個邏輯日且距最後發言 $\ge 2$ 小時」的未封存主對話標記 `is_archived = 1`（不預建空串）；② 收到新訊息時（`daily_rotation.py`）惰性檢查是否跨日封存並建立今日共享主串（`channel = "main"`，標題 `YYYY-MM-DD 對話`）。
  - **昨日脈絡延續**：當今日新主對話累積訊息數 $< 6$ 筆時，自動從近 48 小時內最近一筆已封存主對話擷取最後最多 6 則非 tool 對話（附當地時間戳、限總長 $\le 900$ 字）作為唯讀 `## Previous Day Context` 注入 System Prompt，零額外摘要費用且隔天醒來無縫接軌。
- **活人分段氣泡（M13A）**：由 `app_settings["chat_bubble_split_enabled"]`（預設 `"true"`）控制。開啟時 System Prompt 引導 Agent 在日常聊天使用 `|||` 分成 2–4 則自然短氣泡（結構化表格、報表或程式碼塊維持單一氣泡不拆碎）；資料庫仍以**單一 `messages` 紀錄**保存（不消耗 40 筆滑動記憶視窗），回傳時附上 `bubbles: list[str]` 供 Discord 逐則模擬打字發送、Web 端堆疊渲染。
- **五層記憶動態注入 ＋ L2 語意混合檢索（M11B + M13B-1）**：
  - 提供 `save_user_preference` 與 `delete_user_preference` 工具，及前端「L1 畫像」面板行內編輯與刪除；支援 FTS5 + 向量 RRF（$k = 60$）混合召回與可開關自動語意召回 Top-3。
  - System Prompt 精簡注入五層記憶結構：① 活躍 L1 `user_profile_facts`（僅載入 `status='active'`）；② 最新 `memory_brief`（近 14 天生活脈絡簡報，$\le 600$ 字）；③ 活躍 `relationship_policies`（「該怎麼對待你」最多 8 條原則）；④ 近期相關 `people_entities`（精簡人物關係摘要，上限 10 筆）。

---

## 3. SQLite 單一核心資料庫設計

所有 W.A.S.A.T. 自有資料集中儲存於單一 SQLite 檔案（預設 `data/wasat.db`），啟動時強制執行：
- `PRAGMA journal_mode=WAL;`
- `PRAGMA foreign_keys=ON;`
- `PRAGMA busy_timeout=5000;`

### 3.1 核心資料表（Phase 1 + Phase 2A + M13A + M13B-1）

| 資料表 | 用途 | 關鍵欄位 |
| :--- | :--- | :--- |
| `app_settings` | 系統與全域設定（含功能模組開關：`feature_habits_enabled`、`feature_proactive_enabled`、`feature_reviews_enabled`、`feature_diary_enabled`；主動陪伴與 Worker 設定、**`proactive_desk_whitelist_keywords`**；Discord 設定；Google OAuth 與雙向同步設定；M11B 語意記憶設定：`semantic_memory_enabled`、`semantic_auto_recall_enabled`、`semantic_auto_recall_top_k`、`semantic_auto_recall_min_score`、`embedding_source_mode`、`embedding_provider_id`、`embedding_model`、`embedding_custom_base_url`、`embedding_custom_api_key`（加密）、`semantic_last_indexed_at`、`semantic_last_error`；M13A `chat_bubble_split_enabled`；以及 **M13B-1 `consolidation_enabled`、`consolidation_last_run_at`、`consolidation_watermark_msg_id`、`consolidation_cooldown_hours`、`consolidation_min_new_messages`**） | `key` (PK), `value` (TEXT), `is_secret` (BOOL, 加密存放), `updated_at` |
| `llm_providers` | 命名 LLM 供應商設定檔 | `id` (PK), `name` (UNIQUE), `provider_mode`, `base_url`, `api_key_encrypted`, `default_model`, `cached_models_json`, `is_active`, `created_at`, `updated_at` |
| `personas` | 人設 Markdown（支援完整 CRUD） | `id` (PK), `name`, `content_md`, `is_active`, `updated_at` |
| `conversations` | 對話執行緒（M13A 起 `channel="main"` 代表 Web/Discord 共享之每日主對話；保留 `web`/`discord`/`cubic` 舊資料相容） | `id` (PK), `title`, `channel` (`main`/`web`/`discord`/`cubic`), `is_archived` (INT DEFAULT 0), `created_at`, `updated_at` |
| `messages` | 對話訊息與工具紀錄（每輪回覆維持 1 筆，不受分段氣泡膨脹影響） | `id` (PK), `conversation_id` (FK), `role`, `content`, `tool_calls_json`, `created_at` |
| `messages_fts` | **FTS5 全文檢索虛擬表** | 以 Trigger 與 `messages.content` 同步（`trigram` tokenizer；1–2 字 CJK 自動降級 `LIKE`） |
| `user_profile_facts` | **第 1 層記憶：核心事實、偏好、承諾與界限（M13B-1 擴充）** | 既有 `id` (PK), `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id` (NULLABLE), `updated_at` ＋ **新增 `fact_type` (`fact`\|`preference`\|`commitment`\|`boundary`, DEFAULT `'fact'`)、`source` (`user_explicit`\|`auto_inferred`, DEFAULT `'user_explicit'`)、`confidence` (REAL DEFAULT 1.0)、`status` (`active`\|`superseded`\|`expired`, DEFAULT `'active'`)、`evidence_quote` (TEXT NULL)、`expires_at` (TEXT NULL)** |
| `diary_entries` | **第 2 層記憶：每日筆記、自動日誌與獨立頁邊批註（M13B-1 擴充）** | `id` (PK), `entry_date`, `title`, `mood`, `content`, `tags_json`, `source` (`web`\|`discord`\|`agent`\|`auto_digest`), `created_at`, `updated_at` ＋ **新增 `agent_feedback` (TEXT NULL)、`feedback_updated_at` (TEXT NULL)** |
| `diary_fts` | 日記 FTS5 全文檢索虛擬表 | 以 Trigger 與 `diary_entries(title, content)` 同步（1–2 字 CJK 自動降級 `LIKE`） |
| `memory_briefs` | **第 3 層記憶：近期處境與生活脈絡簡報（M13B-1 新增）** | `id` (PK), `brief_md` (TEXT), `watermark_message_id` (INT), `signals_processed` (INT DEFAULT 0), `created_at` (TEXT) |
| `people_entities` | **第 4 層記憶：人物與關係檔案（M13B-1 新增）** | `id` (PK), `name` (TEXT UNIQUE), `aliases_json` (TEXT DEFAULT `'[]'`), `relationship` (TEXT DEFAULT `''`), `summary` (TEXT DEFAULT `''`), `notes` (TEXT DEFAULT `''`), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'auto_inferred'`), `updated_at` (TEXT) |
| `relationship_policies` | **第 5 層記憶：做夢產物「該怎麼對待你」相處策略（M13B-1 新增）** | `id` (PK), `policy_key` (TEXT UNIQUE), `category` (`banter`\|`warmth`\|`style`\|`boundary`), `instruction` (TEXT), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'auto_inferred'`), `confidence` (REAL DEFAULT 0.7), `active` (INT DEFAULT 1), `updated_at` (TEXT) |
| `interaction_signals` | **隱式反饋與交互元資料（M13B-1 新增）** | `id` (PK), `signal_type` (`discord_reaction`\|`reply_latency`\|`notification_ack`), `message_id` (INT NULL), `discord_message_id` (TEXT NULL), `signal_value` (TEXT), `context_snippet` (TEXT DEFAULT `''`), `processed` (INT DEFAULT 0), `created_at` (TEXT) + `idx_signals_processed_created(processed, created_at)` |
| `schedule_items` | 排程、待辦、提醒與時間線事件（與 Google Calendar & Tasks 雙向同步） | `id` (PK), `kind` (`schedule`/`todo`/`reminder`), `title`, `description`, `category`, `start_at`, `end_at`, `status` (`pending`/`done`/`cancelled`), `remind_at`, `max_delay_hours`, `notified_at`, `created_at` |
| `pomodoro_sessions` | 番茄鐘紀錄（同步寫入時間線） | `id` (PK), `task_title`, `duration_sec`, `elapsed_sec`, `status`, `started_at`, `ended_at` |
| `transaction_drafts` | 記帳待確認草稿（HITL，Web 與 Discord 共用） | `id` (PK), `conversation_id` (NULLABLE), `title`, `amount`, `currency`, `tx_type`, `source_name`, `destination_name`, `category`, `tags_json`, `tx_date`, `status`, `firefly_tx_id`, `created_at`, `updated_at` |
| `habits` | 習慣追蹤定義（支援每日與每週彈性目標及截止日） | `id` (PK), `name` (UNIQUE), `icon`, `color`, `unit`, `target_per_day` (INT DEFAULT 1), `frequency_type` (`daily`\|`weekly`, DEFAULT `'daily'`), `target_per_week` (INT NULL), `end_date` (`YYYY-MM-DD` NULL), `archived` (INT DEFAULT 0), `created_at` |
| `habit_logs` | 每日習慣打卡紀錄 | `id` (PK), `habit_id` (FK → `habits.id` ON DELETE CASCADE), `log_date` (`YYYY-MM-DD`, 當地時區), `count`, `note`, `created_at` |
| `proactive_rules` | 人設主動陪伴與定期回顧規則（**M13B-1 擴充**） | `id` (PK), `name`, `rule_type`, `trigger_type`, `interval_minutes`, `time_of_day`, `day_of_week`, `day_of_month`, `cron_expr`, `prompt_hint`, `enabled`, `last_triggered_at`, `created_at`, `updated_at` ＋ **新增 `desk_only` (INTEGER NOT NULL DEFAULT 0)**（`hydration` 預設為 `1`） |
| `external_sync_links` | 外部日曆與任務雙向映射表 | `id` (PK), `entity_type` (`schedule_item`/`habit`), `local_item_id`, `provider` (`google_calendar`/`google_tasks`), `external_id`, `external_etag`, `last_synced_at`, `UNIQUE(entity_type, local_item_id, provider)` + `idx_ext_sync_provider_ext_id` |
| `monthly_reports` | 月度自動總結報表快照 | `id` (PK), `report_month` (`YYYY-MM`, UNIQUE), `metrics_json`, `summary_md`, `generated_at`, `pushed_at` |
| `memory_embeddings` | **L2 語意向量記憶表（M11B，支援任意維度與雙引擎檢索）** | `id` (PK), `source_type` (`message`\|`diary`), `source_id` (INT), `conversation_id` (INT NULL), `content_preview` (TEXT), `model_name` (TEXT), `dimensions` (INT), `embedding_blob` (BLOB, packed float32), `created_at` (TEXT), `UNIQUE(source_type, source_id)` + `idx_mem_emb_model_dim(model_name, dimensions)` + `idx_mem_emb_conv(conversation_id)` |
| `notifications` | **獨立通知中心與履約統計表（M13A）** | `id` (PK), `source_type` (`proactive`\|`reminder`\|`monthly_report`\|`system`), `source_id` (INT NULL), `title` (TEXT), `message` (TEXT), `avatar_mood` (TEXT DEFAULT `'happy'`), `status` (`pending`\|`done`\|`dismissed`\|`expired`, DEFAULT `'pending'`), `ack_channel` (TEXT NULL: `web`\|`discord`\|`cubic`\|`system`), `created_at` (TEXT), `expires_at` (TEXT NULL), `responded_at` (TEXT NULL) + `idx_notifications_status_created(status, created_at)` |

> **M13B-2 預留表**：`forgotten_tombstones`（不可逆雜湊防寫回墓碑）、`forget_plans`（兩階段唯讀盤點計畫暫存）。

---

## 4. API 與 WebSocket 契約規範（Contracts）

### 4.1 REST API 端點總覽（前綴 `/api/v1`）

| 模組 | 方法與路徑 | 功能說明 |
| :--- | :--- | :--- |
| **Health** | `GET /health` | 服務健康狀態、`env`（`development`/`production`）、脫敏 `firefly_target`、Firefly 連線狀態、已連線終端數量 |
| **Settings** | `GET /settings` / `PUT /settings`<br>`POST /settings/test-llm` / `POST /settings/test-firefly` | 讀取（API Key 遮罩）與更新系統設定（含 `feature_diary_enabled`、`chat_bubble_split_enabled`）及連通性測試 |
| **LLM Providers** | `GET/POST /settings/providers` · `PUT/DELETE /settings/providers/{id}` · `POST /settings/providers/{id}/activate`<br>`POST /settings/providers/fetch-models` · `POST /settings/providers/import-litellm-yaml` | 命名供應商 CRUD、切換啟用、`/v1/models` 探測與 LiteLLM YAML 安全匯入 |
| **Notifications (M13A)** | `GET /notifications?status=all\|pending\|done\|dismissed\|expired&limit=30`<br>`POST /notifications/{id}/ack`<br>`GET /notifications/stats?days=30` | 查詢獨立通知清單與未處理數、單筆標記 `done`（做了）或 `dismissed`（沒做）並同步清除 Cubic/Toast、以及 30 天通知履約率統計 |
| **Finance** | `GET /finance/options` · `GET /finance/summary?range=today\|month&currency=`<br>`POST /finance/transactions` · `GET /finance/transactions/recent?limit=10` · `DELETE /finance/transactions/{tx_id}` | 帳戶/幣別/分類/標籤選項、依幣別摘要、手動記帳、近期交易查詢與一鍵刪帳 |
| **Finance Drafts** | `GET /finance/drafts?status=pending&conversation_id=` · `POST /finance/drafts`<br>`POST /finance/drafts/{id}/confirm` · `POST /finance/drafts/{id}/cancel` | 指定會話待確認草稿、建立草稿（含幣別繼承、帳戶幣別後綴正規化與 `tags`）、確認覆寫寫入 Firefly 或取消 |
| **Agent** | `POST /agent/chat`（回應附 `bubbles: list[str]`）<br>`GET /agent/conversations/daily` · `POST /agent/conversations/daily/rotate`（M13A 每日共享主對話查詢與手動輪替）<br>`GET /agent/conversations?include_archived=false` · `GET/PATCH/DELETE /agent/conversations/{id}`<br>`GET/POST /agent/personas` · `PUT/DELETE /agent/personas/{id}`<br>`GET /agent/memory/profile` · `PATCH/DELETE /agent/memory/profile/{id}`<br>`GET /agent/memory/search?q=&limit=10` | SSE 對話串流（分段氣泡、單輪多草稿、滑動視窗、可選自動語意召回、昨日前情提要、五層記憶注入）、每日共享主會話輪替、人設 CRUD、L1 畫像管理與 Hybrid（FTS5 + 語意向量）混合檢索 |
| **Semantic Memory (M11B)** | `GET /agent/memory/semantic/status` · `PUT /agent/memory/semantic/config`<br>`POST /agent/memory/semantic/test`<br>`POST /agent/memory/semantic/reindex`<br>`DELETE /agent/memory/semantic/index` | 查詢語意記憶狀態與引擎（`sqlite-vec` / `python-cosine`）、更新設定（遮罩保護）、表單即時探測 Embedding 維度、一鍵補建/重建索引與清空索引 |
| **Memory Consolidation (M13B-1 新增)** | `GET /memory/consolidation/status`<br>`POST /memory/consolidation/run`（支援 `force=true`）<br>`GET /memory/consolidation/overview`（回傳最新 `brief`、`people` 與 `policies`） | 查詢上次 L4 做夢整理時間、待處理訊息／Reaction 訊號數、一鍵立即整理記憶與檢視做夢產物 |
| **Scheduler** | `GET/POST/PATCH/DELETE /scheduler/items`<br>`GET /timeline?view=day\|week\|month&date=YYYY-MM-DD`<br>`POST /scheduler/pomodoro/start\|pause\|resume\|stop` · `GET /scheduler/pomodoro/current` | 排程/待辦/提醒 CRUD（附 `synced_providers`，支援 `emit_event`）、時間線聚合與 UTC 牆鐘番茄鐘控制 |
| **Habits** | `GET/POST /habits` · `PATCH/DELETE /habits/{id}`<br>`POST /habits/{id}/log` · `DELETE /habits/logs/{log_id}` · `GET /habits/heatmap?days=365&habit_id=` | 每日與每週彈性習慣 CRUD、打卡/撤銷、Streak 與 365 天熱力圖 |
| **Diary (M11A / M13B-1 升級)** | `GET /diary?month=YYYY-MM&q=&mood=` · `POST /diary` · `GET/PATCH/DELETE /diary/{id}`<br>**`POST /diary/{id}/feedback`** | 日記月份列表、關鍵字/心情篩選、完整 CRUD（自動觸發背景語意索引），以及針對手寫／編輯日記生成或刷新獨立人設頁邊批註（不改動原文） |
| **Reports** | `GET /reports/monthly` · `GET /reports/monthly/{month}` · `POST /reports/monthly/{month}/generate` | 歷史月報清單、查詢指定月份報表與即時重算 |
| **Proactive (M8 / M13B-1 升級)** | `GET/PUT /proactive/config`（含 `desk_whitelist_keywords`）<br>`GET/POST /proactive/rules` · `PATCH/DELETE /proactive/rules/{id}`（含 `desk_only`）· `POST /proactive/rules/{id}/trigger` | 主動陪伴全域設定、情境靜默設定、日/週/月陪伴與回顧規則 CRUD 與試跑端點（靜默時回傳具體 `skipped_reason`） |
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

*(欄位限制：`mood` 列舉 `idle|sleepy|happy|focus|music`；`next_event` $\le 24$ 字元，**嚴格僅查詢尚未結束之未來行程/提醒**；`unread_count` 對應 `notifications` 表中 `status = 'pending'` 之未處理數量)*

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

*(硬上限保護：`top_categories` 最多 4 筆，其餘由後端合併為「其他」；`last_tx.title` $\le 16$ 字元；`last_tx.category` 與 `top_categories[i].name` $\le 8$ 字元。色碼維持 CSS Hex `"#RRGGBB"` 供 React 使用，Phase 2B Lua 端以 `tonumber(color:sub(2), 16)` 轉為 LVGL 整數色碼)*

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

*(硬上限：`task_title` $\le 20$ 字元)*

4. **`AGENT_NOTIFY`（提醒 / 主動通知 / 月報通知彈窗，`ttl_sec = 15`）**

```json
{
  "notification_id": 12,
  "level": "reminder",
  "title": "喝水與伸展提醒",
  "message": "已經坐一陣子囉，起來喝杯水、動動肩膀吧！",
  "avatar_mood": "happy"
}
```

*(硬上限：`title` $\le 16$ 字元，`message` $\le 60$ 字元；`notification_id` 為 M13A 新增之選填整數，100% 向後相容舊端與實體硬體)*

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

1. **IDLE 時鐘與下一日程自動刷新**：後端 `cubic_gateway/hub.py` 每 10 秒檢查變動並廣播（僅取未來未結束之 `next_event` 與 `notifications` 待處理數），前端 `IdleView.tsx` 補上本地每秒刷新備援。
2. **番茄鐘 1 秒即時倒數同步**：後端 `scheduler/pomodoro.py` 以真實 UTC 牆鐘計算並每 1 秒透過 `EventBus` 發佈 `PomodoroUpdatedEvent`。
3. **瞬態狀態 TTL 後端歸位 ＋ 跨通道回覆／核銷自動清除**：收到 `NotificationAckedEvent` 或 `UserRepliedEvent` 或超過 `ttl_sec` 即自動將 `AGENT_NOTIFY` 歸位 `IDLE`，前端 `useCubicStore` 以 `dismissedNotifyTimestamp` 去重杜絕切頁重複彈窗。
4. **前端全域持久 WebSocket 連線**：掛載於最頂層 `App.tsx`。

---

## 5. 前端架構設計（`frontend/`）

前端採用 **Vite ＋ React 18+ ＋ TypeScript（嚴格模式）＋ Tailwind CSS ＋ Recharts ＋ Zustand ＋ lucide-react**，打包為純靜態 SPA。**頂部導覽列維持精簡 5 格**（`Dashboard` / `Agent` / `Timeline` / `Habits` / `Settings`），右側新增輕量「🔔 通知中心」圖示按鈕與下拉抽屜，日記內嵌於 `AgentPage` 切換、月報內嵌於 `TimelinePage` 子分頁。

### 5.1 目錄結構

```text
frontend/src/
├── main.tsx
├── App.tsx                         # 路由、全域版面、頂層 /ws/cubic 持久連線、環境模式同步與主動陪伴浮動 Toast
├── api/
│   ├── client.ts                   # 統一 fetch / 錯誤攔截 / BaseURL 封裝
│   ├── finance.ts                  # 記帳、帳戶/幣別/分類/標籤選項、近期交易刪除與會話隔離草稿 API
│   ├── agent.ts                    # 對話 SSE 串流、每日共享主對話輪替、會話管理、人設 CRUD、L1 記憶與 Hybrid 檢索 API
│   ├── notifications.ts            # (M13A) /api/v1/notifications/* 通知清單、核銷與履約統計 API
│   ├── consolidation.ts            # (M13B-1 新增) /api/v1/memory/consolidation/* 做夢狀態、觸發與產物總覽 API
│   ├── semanticMemory.ts           # (M11B) 語意記憶狀態、設定、測試維度、補建/重建與清空索引 API
│   ├── scheduler.ts                # 排程、時間線（含 synced_providers 與 is_all_day）與番茄鐘 API
│   ├── habits.ts                   # 習慣 CRUD（含每日/每週目標與 end_date）、打卡與熱力圖 API
│   ├── diary.ts                    # (M13B-1 升級) 日記清單、篩選、CRUD 與 requestDiaryFeedback(id) 頁邊批註 API
│   ├── reports.ts                  # 月度報表查詢與即時產生 API
│   ├── proactive.ts                # (M13B-1 升級) 主動陪伴設定（含 desk_whitelist_keywords）、規則 CRUD（含 desk_only）與立即試跑 API
│   ├── discord.ts                  # Discord Bot 狀態、設定、即時啟停與測試推播 API
│   ├── google.ts                   # Google OAuth 授權、雙向開關、拉取間隔與立即雙向同步 API
│   ├── settings.ts                 # 全域設定、功能模組開關、命名 LLM 供應商 API
│   └── cubicWs.ts                  # /ws/cubic WebSocket Client（含指數退避重連與 30s 心跳）
├── stores/
│   ├── useCubicStore.ts            # 虛擬終端即時狀態、全域連線狀態、TTL 倒數與 dismissedNotifyTimestamp 去重
│   └── useAppStore.ts              # 系統設定狀態、主題、appEnv (DEV/PROD) 與功能模組開關狀態
├── components/
│   ├── layout/                     # Navbar (含 🔔 通知中心紅點), NotificationDrawer (M13A), StatusBadges, ProactiveToast (「✓ 做了 / ✕ 沒做」核銷鈕)
│   ├── finance/                    # QuickExpenseForm, TagSelector, CategoryDonutCard, RecentTransactionsCard
│   ├── agent/                      # AgentChatArea, AgentDiarySection, ChatMessageBubble (支援 ||| 分段氣泡堆疊渲染), ConversationSidebar, AgentChatInput, DraftConfirmCard, AgentMemoryPanel, ProfileFactCard, PersonaEditorModal
│   ├── diary/                      # DiarySidebar, DiaryWorkspace (M13B-1 升級：顯示「自動日誌」徽章與獨立「💬 夥伴批註反饋」框及「✨ 請夥伴看看」鈕)
│   ├── timeline/                   # TimelineCharts, TimelineTodoList (過濾 todo/reminder + Google 同步徽章)
│   ├── reports/                    # MonthlyReportView, ReportMetricsCards
│   ├── habits/                     # HabitHeatmap, HabitCard, HabitFormModal
│   ├── settings/                   # DismissibleNoticeBanner, LlmProviderPanel, SemanticMemoryPanel (M11B), FeatureModulesPanel (含對話分段氣泡開關), ProactiveCompanionPanel (M13B-1 升級：單條「僅桌前空檔提醒」與桌前白名單關鍵字), DiscordChannelPanel, GoogleSyncPanel + GoogleSyncConfigFields + GoogleSyncActions, CubicSimulatorCard
│   └── virtual-cubic/              # 68×46mm (aspect-[68/46]) 虛擬 HoloCubic 模擬器
│       ├── VirtualCubicFrame.tsx   # 外框 + 5 顆模擬實體鍵 (L/R/U/D/HOME)
│       ├── IdleView.tsx            # 待機時鐘（含本地即時同步）與下一行程
│       ├── FinancePopupView.tsx    # 今日花費、剩餘預算、4 分類圓餅圖
│       ├── PomodoroView.tsx        # 任務與即時倒數進度條
│       └── AgentNotifyView.tsx     # 提醒與對話氣泡
└── pages/
    ├── DashboardPage.tsx           # 總覽：多幣別切換 + 快速記帳 + 近期交易 + Firefly 連結 + VirtualCubic
    ├── AgentPage.tsx               # 左側支援「💬 對話 / 📓 日記」切換、預設載入每日共享主對話、聊天室與記憶面板
    ├── TimelinePage.tsx            # 支援「📅 時間線與番茄鐘 / 📊 月度總結報表」子分頁切換
    ├── HabitsPage.tsx              # 每日與每週彈性習慣分組統計、打卡卡片與 52 週 GitHub 熱力圖
    └── SettingsPage.tsx            # 功能模組開關、LLM 供應商、語意向量記憶、主動陪伴、Discord Bot、Google 雙向同步、Firefly 與終端測試
```

*(註：完整的「記憶與做夢中心」視覺化面板、人物/策略編輯與安全遺忘介面排於緊接的 **M13B-2**，避免單輪範圍膨脹。)*

### 5.2 多語系（i18n）輕量策略（防 Token 浪費原則）

- **不自製 `scan_i18n.py` 掃描腳本**。
- **前後端職責分離**：後端 API 欄位與錯誤碼維持英文、使用者資料支援 UTF-8；前端待 Phase 2.5 Web 體驗全數定型後於 M14 導入 `react-i18next`。

---

## 6. 基礎設施與部署架構（`infra/`）

### 6.1 兩種 Compose 檔案的明確分工與輕重選配套件支援

1. **`infra/docker-compose.dev.yml`（開發期專用）**：
   - 僅啟動隔離的 `wasat-firefly-dev`（對映本機 Port **`18080`**）與獨立資料庫 `wasat-firefly-dev-db`（Volume: `wasat_dev_firefly_db`）。
   - **完全不碰宿主機原本運行的 `firefly-iii` 容器與資料卷**。
   - 後端直接於 Conda 環境啟動熱重載：`conda activate wasat` → `uvicorn app.main:app --app-dir backend --reload --port 8000`；前端使用 `pnpm dev`。
2. **`infra/docker-compose.yml`（正式自用與開源發佈，v0.8.1+）**：
   - **輕重分離（方案 A）**：核心 `requirements.txt` 維持輕量開箱即用（含 `discord.py`、`httpx`、以及內建純 Python 餘弦向量檢索備援）；進階選配（`litellm`、`sqlite-vec>=0.1.6`）隔離於 `requirements-optional.txt` 並由 `INSTALL_OPTIONAL: ${INSTALL_OPTIONAL:-false}` 控制（預設維持輕量；需要時於 `.env` 設 `INSTALL_OPTIONAL=true` 後重建即可）。
   - 預設啟動 `wasat-backend`（僅對容器內網 `expose: ["8000"]`，不佔用宿主機 Port `8000`；掛載 `../data:/app/data` 與 `../.env:/app/.env:ro`）與 `wasat-frontend`（Port `3000` / Nginx 反向代理 `/api` 與 `/ws` 至後端）。
   - 透過 `extra_hosts: ["host.docker.internal:host-gateway"]` 確保容器內的後端可直接連線至宿主機既有的 Firefly III、本機 Ollama 或 LiteLLM Proxy。
   - 透過 `profiles: ["with-firefly"]` 選配啟動內建 Firefly III。

### 6.2 跨平台路徑與環境變數規範

- Python 一律使用 `pathlib.Path`，嚴禁硬編碼反斜線 `\` 或磁碟機代號（如 `C:\`）。
- 敏感憑證僅存於 `.env`（不入 Git）或透過 `core/security.py` 加密後存於 SQLite；回傳前端一律遮罩；前端表單禁止預填遮罩值覆蓋既有密鑰。

---

## 7. Phase 2A / 2.5 擴充契約（M7–M13A.1 已完成；v2.6 詳定 M13B-1 與 M13B-2）

### 7.1 Milestone 7–13A.1（已完成，`v0.8.1`）
- **M7**：習慣追蹤熱力圖（`habits/`、`HabitsPage`）。
- **M8 / 8.1**：人設主動陪伴引擎（`proactive/`）、功能開關、人設 CRUD、Markdown 聊天室、Firefly 標籤與 L1 畫像編輯刪除。
- **M9 / 9.1**：Discord Bot 通道（6 顆零 Token 指令含 `/help`、單輪多筆草稿與隔離、幣別繼承、習慣 `end_date` 與 `create_habit`）。
- **M10 / 10.1**：排程提醒人設化全通道聯動、Google Calendar & Tasks 單向推送、新對話與 OAuth Secret 防呆修復。
- **M11A / M11.1**：Agent 自動觸發 Google 推送、可隱藏教學提示、週目標習慣（ISO 週連勝）、可選輕量日記、月度自動總結報表（1 號 09:00 ＋ 晚開補跑）、短期記憶 `DESC->reversed` 滑動視窗修復。
- **M12 / M12.1 (`v0.6.1`)**：`loop.py` 拆出 `history.py` 與工具持久化、跨通道回覆消音、Agent 排程全控工具、Google 雙向增量同步與防迴圈、單日查詢與假 1439 分鐘修復、UTC 牆鐘番茄鐘、歷史當地時間戳前綴、待辦清單過濾與過去日曆自動完成。
- **M11B (`v0.7.0`)**：選配語意向量記憶（雙模式 OpenAI 相容 Embedding、雙引擎 `sqlite-vec`/Python 餘弦、Hybrid RRF、可開關自動語意召回 Top-3）。
- **M13A (`v0.8.0`)**：獨立通知中心與履約統計、Discord `#notify`/`#chat` 分流與記帳卡搬家、活人分段氣泡、Web/Discord 共享每日主對話（開機＋04:00 換日自動封存與昨日前情延續）、時間戳回音與 HoloCubic 過期行程修復。
- **M13A.1 (`v0.8.1` 熱修)**：修復 `BUG-010`（帳戶 `(TWD)` 後綴自動正規化）與 `BUG-011`（核對當前時間與防複讀）。

### 7.2 Milestone 13B-1 — 情境靜默守衛 ＋ 五層記憶底座 ＋ 自動日誌批註 ＋ Discord Reaction ＋ L4 做夢核心（本次執行）

1. **選項 B ＋ L1 規則聯動之桌前提醒靜默守衛（`backend/app/proactive/context_guard.py`）**：
   - `proactive_rules.desk_only`（預設 `hydration` 為 `1`，其餘 `0`）。
   - 觸發 `desk_only == 1` 規則前執行零 Token 守衛：
     1. 番茄鐘進行中 → 靜默略過（`skipped: pomodoro_running`）。
     2. 查詢進行中之非全天 `kind='schedule'` 行程（`start_at <= now <= end_at`，缺 `end_at` 視為 `+60 分鐘`）：
        - 合併規則來源：`app_settings["proactive_desk_whitelist_keywords"]`（預設 `"寫程式,讀書,辦公,自習,coding,study,work,focus"`）＋ L1 `user_profile_facts` 中 `status='active'` 且 `category='proactive'` 的 `desk_work_keywords` 與 `away_schedule_keywords`（以逗號／頓號／換行切分）。
        - 判定優先序：**命中 `away_schedule_keywords`（L1 明確外出關鍵字）→ 必靜默** ＞ **命中 `desk_work_keywords` 或系統桌前白名單 → 放行提醒** ＞ **其餘進行中行程 → 靜默略過**（`skipped: busy_in_schedule`）。
   - Agent 透過 `save_user_preference` 支援自然語言調整 L1 規則（例如「行程寫『圖書館』我也算在電腦前」「行程寫『羽球』不要提醒喝水」）。

2. **日記雙軌共筆（靜默自動草稿 ＋ 原文保護頁邊批註）**：
   - L4 做夢時自動為昨日尚未有日誌的日期彙整對話、花費、習慣、完成行程與通知履約率，**靜默**寫入 `diary_entries(source='auto_digest')`（不推送吵雜通知）。
   - 使用者親手寫日記、編輯日記或點擊「✨ 請夥伴看看」時，由 `diary/feedback.py` 呼叫 Worker LLM 生成獨立批註寫入 `agent_feedback` 欄位，**絕不修改使用者原文**。

3. **Discord Emoji Reaction 隱式反饋收集**：
   - `channels/discord/message_handler.py` 記錄 Bot 發出氣泡之 `discord_message_id -> (local_message_id, snippet)` 輕量快取（上限 500 筆）。
   - `channels/discord/manager.py` 監聽 `on_raw_reaction_add`（僅記錄白名單用戶對 Bot 訊息按下的 Emoji），以獨立短連線寫入 `interaction_signals(signal_type='discord_reaction')`。

4. **L4 夜間「做夢／覆盤」自動壓縮管線（`backend/app/memory_consolidation/`）**：
   - 單進程 `asyncio.Lock` ＋ 4 小時冷卻鎖（手動 `force=True` 可強制執行）。
   - 雙通道觸發：快通道（距 `watermark_msg_id` 新增 $\ge 15$ 則使用者訊息且過冷卻期，背景非阻塞執行）＋ 慢通道（每日當地 `03:30` APScheduler ＋ Docker 啟動補跑）。
   - 產出 4 步：自動日誌草稿 → 事實與人物抽取（嚴守 `user_explicit` 不可被覆寫，自動標記 `superseded`）→ 滾動更新 `memory_briefs`（$\le 600$ 字）→ 結合 `interaction_signals`（Reactions）與 7 天通知履約率微調 `relationship_policies`（上限 8 條，禁情緒煽動）。
   - `agent/persona.py` 自動精簡注入最新 `memory_brief`、活躍 `relationship_policies` 與精簡 `people_entities`。

### 7.3 Milestone 13B-2 — 兩階段安全遺忘管線 ＋ 前端記憶與做夢中心（緊接執行）
- 新增 `forgotten_tombstones`（不可逆雜湊防寫回墓碑）與 `forget_plans`，實作嚴格兩階段遺忘工具（`plan_forget_memory` 唯讀盤點列舉範圍與清不掉之處 → 明確確認後才執行 `execute_forget_plan` 停做夢鎖、按 ID 刪除、寫墓碑、驗證 FTS5/向量索引清空）。
- 前端新增「記憶與做夢中心」面板：檢視與管理近況簡報、人物檔案、相處策略條目、待處理訊息／Reaction 數、一鍵「🌙 立即整理記憶」與匯出 Markdown 記憶備份。

### 7.4 後續排程（M13C / M14）
- **M13C（保留延後）**：Stretchly 節奏微休息引擎 ＋ 本機在席感知 ＋ HoloCubic `BREAK_COMPANION`。
- **M14（壓軸收尾）**：前端 `react-i18next` 多語系語料提取。