# W.A.S.A.T. 系統架構設計書（Architecture Specification）

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **版本**：v2.7（真正完整無刪減整併版：完整保留 v2.1–v2.6 全部 Phase 1 / Phase 2A / M13A / M13B 規格、資料表欄位、REST 查詢參數、`/ws/cubic` 硬上限與前後端完整目錄樹，記錄 `v0.9.0` / M13B-1 & M13B-2 已落地項目，並正式詳定第 7.2 節 **Milestone 13C**「宿主機在席感知與零依賴 `tools/presence_agent.py` ＋ 醫學實證 Stretchly 微休息引擎（20-20-20 護眼／每小時伸展，健康優先可選暫停開關）＋ HoloCubic `BREAK_COMPANION` 第五態互動 ＋ `BUG-012`～`BUG-015` 體驗修復」完整契約）  
> **基準文件**：`docs/PROJECT_BLUEPRINT.md` (v1.3)、`docs/REFERENCE_AUDIT.md`、`docs/PHASE2A_ROADMAP.md`、`docs/M13B_PLAN.md`、`docs/M13C_PRESENCE_AND_DECISION_PLAN.md`  
> **適用對象**：開發者、開源貢獻者，以及協作 AI（OpenClaw / Antigravity）

---

## 1. 架構總覽與模組依賴規則

W.A.S.A.T. 採用 **「模組化單體後端（Modular Monolith）＋ 內部事件匯流排（EventBus）＋ 純 SPA 前端 ＋ 反向 WebSocket 硬體閘道」** 架構。這能在保持單一專案好部署的同時，徹底杜絕跨模組循環依賴與義大利麵程式碼。

### 1.1 端到端資料流圖

```text
[Web Dashboard / Notif / Browser]  [Host presence_agent.py]  [(P2A/2.5) Discord]  [(P2A) Google]  [(P2B) HoloCubic]
       | REST / SSE / WS              | HTTP Heartbeat 15s    | #chat/#notify/React  ^ v REST       | LAN WS
=======v==============================v=======================v======================|=|============v=============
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
     | - Safe Forget |----->| notifications/  |      +---------+---------+
     +-------+-------+      +--------+--------+      | presence/ (M13C)  |
             |                       |  ^ (Pull)     | - Host Heartbeat  |
             v                       |  |            | - Break Engine    |
     +---------------+               |  |            +---------+---------+
     | llm/          |               v  |                      v
     | - OpenAI SDK  |      +-----------------------------------------------+
     | - Embeddings  |      |          core/events.py (EventBus)            |
     | - (Opt)LiteLLM|      +-------+---------------+---------------+-------+
     +---------------+              |               |               |
                                    v               v               v
                            +--------------+ +-------------+ +---------------------+
                            | cubic_gateway| | proactive/  | | integrations/google |
                            | - 5-State Hub| | reports/    | | - Push (EventBus)   |
                            | - BREAK_COMP | | memory_     | | - Pull (APScheduler)|
                            | - Ack -> IDLE| | consolid.   | +---------------------+
                            |              | | discord/    |
                            +--------------+ +-------------+
```

### 1.2 嚴格模組依賴矩陣（防循環引用）

| 模組 | 允許依賴的內部模組 | 嚴格禁止依賴 |
| :--- | :--- | :--- |
| `core/` | 無（最底層基礎設施，含 `locks.py` 跨模組共享鎖） | 禁止 import 任何業務模組 |
| `llm/` | `core/`（含 `embedding_client.py` 呼叫 OpenAI 相容 `/embeddings`） | `agent/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `notifications/` (P2.5) | `core/`（可向 `EventBus` 發佈 `NotificationAckedEvent`） | `agent/`, `llm/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `memory_consolidation/` |
| `finance/` | `core/`（可向 `EventBus` 發佈 `TransactionRecordedEvent`） | `agent/`, `cubic_gateway/`, `scheduler/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `scheduler/` | `core/`（可向 `EventBus` 發佈排程與番茄鐘事件） | `agent/`, `cubic_gateway/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `habits/` (P2A) | `core/`（可向 `EventBus` 發佈習慣事件） | `agent/`, `cubic_gateway/`, `llm/`, `finance/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `presence/` (P2.5 — M13C) | `core/`（發佈 `BreakTriggeredEvent` / `BreakUpdatedEvent` / `BreakEndedEvent`）、`notifications/`（寫入微休息履約紀錄 `source_type='break'`）、`scheduler/`（可選檢查番茄鐘與外出行程） | `agent/`, `llm/`, `cubic_gateway/`, `finance/`, `habits/`, `diary/`, `proactive/`, `reports/`, `channels/`, `integrations/`, `memory_consolidation/` |
| `diary/` (P2A) | `core/`（新增/更新/刪除日記時向 `EventBus` 發佈 `MemoryIndexRequestedEvent` / `MemoryDeleteRequestedEvent`）、`llm/`（`feedback.py` 呼叫 Worker 生成獨立頁邊批註，絕不 import `agent/`） | `agent/`, `cubic_gateway/`, `finance/`, `scheduler/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `agent/` | `core/`（發佈 `UserRepliedEvent` 與訂閱向量索引事件）、`llm/`、`finance/`（透過 Tool）、`scheduler/`（透過 Tool）、`habits/`（透過 Tool）、`diary/`（透過 Tool）、`notifications/`（透過工具與唯讀待處理通知摘要） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/`, `presence/`（通知與外部同步一律透過 `EventBus` 發佈） |
| `proactive/` (P2A) | `core/`（訂閱 `ReminderTriggeredEvent`）、`llm/`、`agent/`（讀取人設、畫像與 L1 靜默規則）、`notifications/`（寫入獨立通知表，不污染對話串）、`scheduler/`（含進行中行程與番茄鐘守衛）、`habits/`（讀取今日未完成習慣）、`finance/`（唯讀）、`diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/`（一律透過 `EventBus` 推播） |
| `reports/` (P2A) | `core/`（發佈 `ProactiveMessageEvent`）、`llm/`、`agent/`（讀取人設與畫像）、`notifications/`、`finance/`（唯讀）、`scheduler/`（唯讀）、`habits/`（唯讀）、`diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `memory_consolidation/` |
| `memory_consolidation/` (P2.5 — M13B) | `core/`（發佈向量索引/刪除事件）、`llm/`（背景 Worker）、`agent/`（唯讀人設/畫像/對話與寫入 L1 候選）、`diary/`、`notifications/`、`scheduler/`、`habits/`、`finance/`（唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `proactive/`, `reports/` |
| `cubic_gateway/` | `core/`（訂閱 `EventBus`，含 `UserRepliedEvent`、`NotificationAckedEvent`、`BreakTriggeredEvent`、`BreakUpdatedEvent`、`BreakEndedEvent`） | `agent/`, `llm/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `integrations/` (P2A) | `core/`（訂閱 `EventBus`）、`scheduler/`（拉取寫入時傳 `emit_event=False` 防迴圈）、`habits/`（唯讀帶截止日習慣） | `agent/`, `llm/`, `cubic_gateway/`, `channels/`, `proactive/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `channels/` (P2A) | `core/`（訂閱 `EventBus`、發佈 `UserRepliedEvent`）、`agent/`、`scheduler/`、`finance/`、`habits/`、`notifications/`（Discord Reaction 透過獨立 SQLite 短連線寫入 `interaction_signals`，不依賴 `memory_consolidation/`） | `cubic_gateway/`, `proactive/`, `integrations/`, `reports/`, `presence/`, `memory_consolidation/` |

> **設計核心**：
> 1. **通知與對話完全解耦（M13A）**：日常主動陪伴、排程到點提醒、月報摘要與微休息紀錄統一寫入獨立模組 **`notifications/`**（`notifications` 資料表），不再塞入 Web 對話串污染歷史會話；Web 端由獨立通知中心與浮動 Toast 直接提供 `[✓ 做了]` / `[✕ 沒做]` 確認。
> 2. **Discord `#notify` 與 `#chat` 職責分離（M13A）**：`#notify` 專職純通知推送與記帳確認卡片（禁止於 `#notify` 觸發 Agent 聊天回話）；`#chat` 專職自然對話（分段氣泡輸出＋自然提及完成時自動核銷對應通知）。
> 3. **Web & Discord 每日共享主對話（M13A）**：Web 與 Discord 預設共用同一串 `channel="main"` 今日主對話；於 Docker 啟動與跨當地 04:00 換日線（且靜置 $\ge 2$ 小時）自動封存昨日對話，並在新串初期自動帶入昨日前情提要，確保畫面清爽又不斷片。
> 4. **零同步迴圈與非阻塞向量索引**：`agent/` 操作排程／習慣一律經由 `service.py` 發佈事件；`integrations/google/pull_service.py` 拉取寫入一律帶 `emit_event=False`；`diary/` 與 `agent/` 寫入向量索引皆透過 `EventBus` 以獨立短連線背景完成。
> 5. **情境靜默守衛零 Token 原則（M13B-1）**：`proactive/context_guard.py` 在呼叫 Worker LLM 之前，直接查 SQLite 進行中行程、番茄鐘狀態、`app_settings` 桌前白名單關鍵字，以及 L1 `user_profile_facts` 的 `category='proactive'` 規則（`desk_work_keywords` / `away_schedule_keywords`）做確定性裁決。
> 6. **使用者明示壓倒一切（`user_explicit > auto_inferred`）**：任何背景 L4 做夢萃取絕不可覆寫使用者親手建立或明確指定的 `user_profile_facts`、`people_entities` 與 `relationship_policies`。
> 7. **安全遺忘兩階段鐵律（M13B-2）**：遺忘計畫須先唯讀盤點並取得使用者明確確認；執行時必先鎖定 `CONSOLIDATION_LOCK`、僅依 ID 清理、寫入不可逆雜湊墓碑並驗證檢索已刷新。
> 8. **在席感測零侵入與隱私最小化（M13C）**：`tools/presence_agent.py` 採純標準庫實作，**只讀取作業系統「距上次輸入秒數 (`idle_sec`)」與「是否全螢幕 (`is_fullscreen`)」**，絕不側錄鍵盤按鍵、滑鼠座標、視窗標題或螢幕畫面；僅透過本機 HTTP POST 送往 `localhost`。
> 9. **健康優先可選開關（M13C）**：`break_pause_during_fullscreen` 與 `break_pause_during_pomodoro` 皆為獨立設定開關（**預設皆為 `false`**，確保不會因打遊戲或長時間專注而犧牲護眼與久坐健康）。

---

## 2. 後端模組設計（`backend/` ＋ `tools/`）

後端採用 **Python 3.11+（Conda 環境 `wasat` ＋ `requirements.txt`）＋ FastAPI ＋ Pydantic v2 ＋ SQLite（`aiosqlite` / SQLAlchemy 2.0 Async）**。

### 2.1 目錄與檔案職責

```text
tools/
└── presence_agent.py           # (M13C 新增) 零外部依賴本機在席心跳代理（Windows Tier-1 ctypes 實測；macOS/Linux best-effort 備援）

backend/
├── requirements.txt            # 核心必裝套件（FastAPI, Pydantic, aiosqlite, APScheduler, httpx, openai, cryptography, pyyaml, discord.py）
├── requirements-optional.txt   # 重型或選配加速套件（litellm, sqlite-vec>=0.1.6；未安裝仍可由純 Python 餘弦引擎零報錯運作）
├── requirements-dev.txt        # 開發測試套件（pytest, pytest-asyncio, respx, ruff）
├── tests/                      # pytest 單元與 API 測試（全數使用記憶體 SQLite 與 Mock Firefly / Discord / Google / Embedding）
└── app/
    ├── main.py                 # 極簡 FastAPI 進入點（< 80 行紅線）
    ├── api_router.py           # 集中掛載所有模組 Routers
    ├── core/
    │   ├── lifespan.py         # FastAPI Lifespan 啟停管理（DB / 過去行程整理 / 跨日舊對話封存 / Scheduler / Proactive / MonthlyReport / MemoryConsolidation / PresenceBreakEngine / CubicHub / Discord / GoogleSync / VectorMemory）
    │   ├── locks.py            # 跨模組共享鎖（CONSOLIDATION_LOCK，避免做夢與安全遺忘併發寫入）
    │   ├── config.py           # Pydantic BaseSettings（讀取 .env，全面使用 pathlib.Path）
    │   ├── database.py         # SQLite 連線管理、WAL 模式與平滑遷移
    │   ├── schema_ddl.py       # 集中核心業務資料表與 FTS5 DDL 定義（含 notifications、memory_embeddings）
    │   ├── schema_ddl_memory.py # (M13B 拆出) 五層記憶、互動訊號與安全遺忘墓碑／計畫 DDL 定義
    │   ├── security.py         # Fernet 對稱加密（資料庫內敏感 API Key / Bot Token / OAuth Token / Embedding Key 加解密與遮罩）
    │   ├── events.py           # 輕量級 Async EventBus（含 UserRepliedEvent、NotificationAckedEvent、BreakTriggeredEvent、BreakUpdatedEvent、BreakEndedEvent、MemoryIndexRequestedEvent、MemoryDeleteRequestedEvent）
    │   └── schemas.py          # 共用分頁、錯誤回應模型
    ├── llm/
    │   ├── base.py             # LLMClient 抽象介面與統一 Message/ToolCall 型別
    │   ├── openai_client.py    # 預設路徑：官方 openai AsyncOpenAI SDK（支援本機 Ollama / LiteLLM Proxy 免 Key）
    │   ├── litellm_client.py   # 進階選配：延遲載入 litellm（未安裝時優雅報錯，不影響啟動）
    │   ├── embedding_client.py # (M11B) 純 httpx 非同步呼叫標準 OpenAI 相容 POST {base_url}/embeddings（共用供應商或獨立外部 API，本機免 Key）
    │   ├── discovery.py        # 呼叫 GET {base_url}/models 探測模型清單，並解析 LiteLLM config.yaml
    │   └── factory.py          # 依據設定、啟用中供應商或指定 worker_provider_id 建立 LLMClient 實例
    ├── notifications/          # (Phase 2.5 — M13A) 獨立通知中心與履約統計核心（M13C 支援 source_type='break'）
    │   ├── schemas.py          # NotificationItem, NotificationAckRequest, NotificationStatsResponse
    │   ├── service.py          # 建立通知、惰性過期結算(expired)、確認/關閉(done/dismissed)、模糊核銷與 30 天履約統計
    │   └── router.py           # /api/v1/notifications/*
    ├── presence/               # (Phase 2.5 — M13C 新增) 宿主機在席狀態追蹤與 Stretchly 節奏微休息引擎
    │   ├── schemas.py          # 心跳封包、在席狀態、微休息設定與操作回應模型
    │   ├── config.py           # 讀寫 app_settings 微休息與在席設定（預設 20-20-20 護眼 + 60m/5m 伸展）
    │   ├── ideas.py            # 內建醫學實證護眼喝水與久坐伸展點子庫（零 LLM 消耗）
    │   ├── engine.py           # 記憶體 PresenceTracker 牆鐘累計在席時間、自然離席歸零、可選暫停開關、延後/略過/完成與 EventBus 廣播
    │   └── router.py           # /api/v1/presence/*
    ├── finance/
    │   ├── client.py           # Firefly III REST API v1 非同步封裝（分頁分類/標籤查詢、轉帳、刪除、Cash Account 預設與 422/503 分流）
    │   ├── schemas.py          # 交易、草稿確認（含 tags 與 validation_warnings）、帳戶幣別選項與分類摘要模型
    │   ├── drafts.py           # 兩階段記帳草稿 CRUD（含 conversation_id 隔離、帳戶原生幣別繼承、後綴正規化，及 M13C 補齊 BUG-012 過期與重開舊草稿自動清理）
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
    ├── diary/                  # (Phase 2A / M13B-1) 輕量個人日記、FTS5 檢索、自動每日草稿與獨立頁邊批註
    │   ├── schemas.py          # 日記建立/更新/列表/搜尋模型（含 mood 列舉、tags 與 agent_feedback）
    │   ├── service.py          # 日記 CRUD（發佈 MemoryIndexRequestedEvent / MemoryDeleteRequestedEvent）、FTS5/LIKE 檢索與心情統計
    │   ├── feedback.py         # 獨立頁邊批註生成（呼叫 Worker LLM，絕不改寫使用者原文）
    │   └── router.py           # /api/v1/diary/*（含 POST /diary/{id}/feedback）
    ├── reports/                # (Phase 2A) 月度自動總結報表引擎
    │   ├── schemas.py          # 月報結構化指標（多幣別隔離財務、時間線/番茄鐘、每日/週習慣、日記心情）與報表回應模型
    │   ├── aggregator.py       # 跨模組唯讀資料聚合
    │   ├── service.py          # 呼叫背景 Worker LLM 套用人設生成月度總結、持久化至 monthly_reports 與寫入 notifications 推播
    │   ├── scheduler.py        # 每月 1 號 09:00（使用者時區）排程 ＋ Docker 晚開啟動補跑檢查（冪等防重複）
    │   └── router.py           # /api/v1/reports/*
    ├── proactive/              # (Phase 2A / M13A / M13B-1) 主動提醒、到點提醒與情境靜默守衛
    │   ├── schemas.py          # 陪伴規則（支援 interval/daily/weekly/monthly/cron、desk_only）、免打擾、桌前白名單與 Worker 設定模型
    │   ├── prompt_builder.py   # 生活上下文組裝器
    │   ├── context_guard.py    # 選項 B 桌前行程白名單 ＋ L1 規則聯動 ＋ 番茄鐘靜默守衛
    │   ├── reminders.py        # 訂閱 ReminderTriggeredEvent 轉人設提醒寫入 notifications 並發佈 ProactiveMessageEvent
    │   ├── service.py          # 規則 CRUD、跨午夜免打擾、情境守衛檢查、Worker LLM 生成寫入 notifications 並發佈 ProactiveMessageEvent
    │   ├── scheduler.py        # 將啟用中的 proactive_rules 同步註冊至 APScheduler
    │   └── router.py           # /api/v1/proactive/*
    ├── memory_consolidation/   # (Phase 2.5 — M13B-1/2 已落地) L4 夜間做夢覆盤、實體 CRUD 與 Markdown 記憶匯出
    │   ├── schemas.py          # 整理狀態、簡報、人物、策略與實體 CRUD 模型
    │   ├── signals.py          # interaction_signals 寫入與批次讀取輔助
    │   ├── digest.py           # 每日自動日誌（auto_digest）彙整生成
    │   ├── prompts.py          # 做夢覆盤 Prompt 模板
    │   ├── overview.py         # 總覽查詢聚合（brief / people / policies / pending stats）
    │   ├── store.py            # 記憶產物持久化與 user_explicit 保護寫入邏輯
    │   ├── dreamer.py          # L4 做夢核心：CONSOLIDATION_LOCK、4h 冷卻、快慢雙通道、事實/人物/簡報/相處策略更新
    │   ├── scheduler.py        # 每日當地 03:30 排程 ＋ Docker 啟動補跑檢查
    │   ├── crud.py             # 人物檔案與相處策略 CRUD
    │   ├── exporter.py         # Markdown 記憶備份包匯出
    │   └── router.py           # /api/v1/memory/consolidation/*
    ├── channels/               # (Phase 2A / M13A / M13B-1) 外部隨身通訊通道
    │   └── discord/
    │       ├── schemas.py      # Discord 設定、執行狀態與測試推播 Pydantic 模型
    │       ├── config.py       # 讀寫加密 Bot Token、Allowlist User ID、推播/對話頻道與啟用開關
    │       ├── views.py        # Embed 建構器與 HITL 互動按鈕（警告前置鎖定），延遲匯入 discord
    │       ├── commands.py     # 6 顆零 Token Slash Commands (/help, /summary, /habit, /today, /pomo, /new) 與白名單守衛
    │       ├── message_handler.py # 共用每日主對話、#notify 靜默過濾、#chat 分段氣泡發送、記帳草稿卡導流至 #notify、氣泡訊息映射快取
    │       ├── manager.py      # 非同步 Bot 生命週期管理器、EventBus 訂閱推播至 #notify 與 on_raw_reaction_add 寫入 interaction_signals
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
    │   ├── daily_rotation.py   # Web/Discord 每日共享主對話（channel="main"）、啟動/04:00 惰性封存輪替與昨日前情提要擷取
    │   ├── bubbles.py          # 分段氣泡安全切分器（保護程式碼塊/表格；M13C 補安全空行 \n\n 備援切分）與防時間戳回音正則剝離
    │   ├── history.py          # 滑動視窗載入（僅為 user 訊息加當地 [MM/DD HH:MM] 前綴；M13C 近 3 則 assistant 保留 ||| 格式防退化、孤兒 tool 修剪）
    │   ├── conversations.py    # 歷史會話封存/隱藏、改名與刪除（100% 保護 L1 記憶並同步清理對應向量索引）
    │   ├── context_blocks.py   # System Prompt 動態上下文區塊組裝輔助
    │   ├── tool_definitions.py # 工具 Schema 定義（含安全遺忘、記帳、通知核銷、排程全控、日記、週習慣、L1 刪除）
    │   ├── tools.py            # 工具執行派發註冊表
    │   ├── finance_tools.py    # 記帳提案工具實作（propose_transaction 等）
    │   ├── notification_tools.py # acknowledge_notification 工具（於 #chat 自然提及已完成時核銷待處理通知）
    │   ├── schedule_tools.py   # list_schedules、update_schedule、complete_schedule、delete_schedule、get_pomodoro_status
    │   ├── profile_tools.py    # L1 長期用戶偏好寫入（save_user_preference）與精準刪除（delete_user_preference）
    │   ├── habit_tools.py      # list_habits、create_habit（含 frequency_type, target_per_week, end_date）與 log_habit
    │   ├── diary_tools.py      # write_diary 與 search_diary 工具實作（依 feature_diary_enabled 生效）
    │   ├── forget_tools.py     # (M13B-2 已落地) plan_forget_memory 與 execute_forget_plan 兩階段安全遺忘工具
    │   ├── persona.py          # Markdown 人設 CRUD、分段氣泡語氣規則、即時番茄鐘與待處理通知摘要注入，並精簡注入 memory_brief、relationship_policies 與 people_entities 摘要
    │   ├── memory.py           # L1 用戶畫像 CRUD（含 PATCH/DELETE、僅載入 status='active'）+ 統一搜尋入口（呼叫 hybrid_search）
    │   ├── tombstones.py       # (M13B-2 已落地) 不可逆 SHA-256 防寫回墓碑建立與比對邏輯
    │   ├── forget_service.py   # (M13B-2 已落地) 兩階段安全遺忘管線（鎖定 CONSOLIDATION_LOCK、依 ID 清理、寫墓碑與刷新檢索驗證）
    │   ├── semantic_schemas.py # (M11B) 語意記憶設定與狀態模型
    │   ├── semantic_config.py  # (M11B) 語意記憶設定讀寫、遮罩防覆寫與引擎狀態偵測（sqlite-vec vs python-cosine）
    │   ├── vector_index.py     # (M11B) 向量 BLOB 序列化與雙引擎相似度檢索輔助
    │   ├── vector_memory.py    # (M11B) 雙引擎向量索引、EventBus 非阻塞背景寫入/清理、批次補建/重建索引
    │   ├── hybrid_search.py    # (M11B) FTS5/LIKE ＋ 向量餘弦 RRF 混合召回、以及可開關之自動語意召回 Top-3 格式化
    │   ├── semantic_router.py  # (M11B) /api/v1/agent/memory/semantic/* 設定、測試、重建與清空端點
    │   ├── schemas.py          # 對話請求/回應與 SSE 串流事件格式
    │   └── router.py           # /api/v1/agent/*
    ├── cubic_gateway/
    │   ├── protocol.py         # WebSocket 封包 Pydantic 模型（M13C 新增 BREAK_COMPANION 第五態，AGENT_NOTIFY 含 notification_id，Unicode 截斷）
    │   ├── state_machine.py    # 五態切換引擎（IDLE / FINANCE_POPUP / POMODORO / AGENT_NOTIFY / BREAK_COMPANION）
    │   ├── idle_context.py     # IDLE 未來未結束行程與待處理通知數查詢輔助
    │   ├── hub.py              # 多連線 WS Manager + 背景週期性 IDLE 時鐘刷新 + 瞬態 TTL 自動歸位 + Ack/Reply/Break 事件聯動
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
- **選配背景 Worker 路由**：`llm/factory.py` 提供 `get_llm_client_for_provider(provider_id: int | None)`；當 `proactive`（定時陪伴、到點提醒人設化）、`reports`（月度總結敘事生成）、`diary/feedback`（日記頁邊批註）與 `memory_consolidation`（L4 做夢覆盤）執行背景任務時，一律優先使用 `app_settings["worker_provider_id"]` 指定之輕量／本機供應商（如 `wasat-fast`，未設定或已刪除則平滑回退主供應商）。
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
- **多幣別防呆統計、帳戶原生幣別繼承與草稿防呆（HITL）**：
  - 嚴禁跨幣別混加（含月度報表 `reports/aggregator.py` 一樣嚴格依幣別分組）。
  - Agent 呼叫 `propose_transaction` 未指定幣別時，後端自動繼承所選資產帳戶之 `currency_code`；若小模型連同選項上的幣別後綴一併傳入（如 `"Cash wallet (TWD)"`），`finance/drafts.py` 自動正規化剝除後綴並比對帳戶名稱（M13A.1 `BUG-010` 修復）。
  - **過期與殭屍草稿自動清理（M13C `BUG-012`）**：查詢待確認草稿自動過濾已封存舊會話與逾 24 小時之過期草稿；同會話重開草稿時自動取消舊無效／重複草稿。
  - 支援單輪多筆草稿與 `conversation_id` 隔離；上游 Firefly `422` 與 `503` 明確分流；Firefly 離線時絕不阻斷主服務或月報生成。

### 2.4 Agent 短期記憶滑動視窗、每日共享主對話、分段氣泡、五層記憶與安全遺忘

- **短期記憶防回音鐵律（M11.1 / M13A / M13A.1）**：`agent/history.py` 以 `ORDER BY id DESC LIMIT 40` 取得最新訊息反轉正序並修剪孤兒 `tool`；**僅對 `role == "user"` 訊息加上當地 `[MM/DD HH:MM]` 前綴**（禁止加在 `assistant` 訊息上），且於輸出端再執行一次防禦性正則剝離（`strip_echoed_timestamps`）。
- **Web & Discord 每日共享主對話與跨日無縫延續（M13A）**：
  - 採**當地時區 04:00 換日線**定義「邏輯日」（`logical_date = (local_dt - 4h).date()`），並附 **2 小時靜置保護**（避免熬夜聊到 04:05 被腰斬）。
  - **雙觸發自動封存**：① Docker / 後端啟動時（`lifespan.py`）自動將屬於「前一個邏輯日且距最後發言 $\ge 2$ 小時」的未封存主對話標記 `is_archived = 1`（不預建空串）；② 收到新訊息時（`daily_rotation.py`）惰性檢查是否跨日封存並建立今日共享主串（`channel = "main"`，標題 `YYYY-MM-DD 對話`）。
  - **昨日脈絡延續**：當今日新主對話累積訊息數 $< 6$ 筆時，自動從近 48 小時內最近一筆已封存主對話擷取最後最多 6 則非 tool 對話（附當地時間戳、限總長 $\le 900$ 字）作為唯讀 `## Previous Day Context` 注入 System Prompt，零額外摘要費用且隔天醒來無縫接軌。
- **活人分段氣泡（M13A / M13C 修復 `BUG-013`）**：由 `app_settings["chat_bubble_split_enabled"]`（預設 `"true"`）控制。開啟時 System Prompt 引導 Agent 在日常聊天使用 `|||` 分成 2–4 則自然短氣泡；`bubbles.py` 補上**程式碼塊／清單／表格安全的 `\n\n` 空行段落備援切分**，同時在 `history.py` 對**近 3 則歷史 `assistant` 訊息保留 `|||` 格式**（更早期才轉為換行）避免上下文風格退化。資料庫仍以**單一 `messages` 紀錄**保存，不消耗 40 筆滑動記憶視窗。
- **五層記憶動態注入 ＋ L2 語意混合檢索 ＋ 安全遺忘（M11B + M13B-1/2）**：
  - 提供 `save_user_preference` 與 `delete_user_preference` 工具，及前端「L1 畫像」面板行內編輯與刪除；支援 FTS5 + 向量 RRF（$k = 60$）混合召回與可開關自動語意召回 Top-3。
  - System Prompt 精簡注入五層記憶結構：① 活躍 L1 `user_profile_facts`（僅載入 `status='active'`）；② 最新 `memory_brief`（近 14 天生活脈絡簡報，$\le 600$ 字）；③ 活躍 `relationship_policies`（「該怎麼對待你」最多 8 條原則）；④ 近期相關 `people_entities`（精簡人物關係摘要，上限 10 筆）。
  - 兩階段安全遺忘管線（`agent/forget_service.py` + `agent/tombstones.py`）先唯讀盤點、經明確確認後鎖定 `CONSOLIDATION_LOCK` 僅依 ID 清理、寫入不可逆 SHA-256 墓碑防寫回並驗證 FTS5/向量索引已刷新。

---

## 3. SQLite 單一核心資料庫設計

所有 W.A.S.A.T. 自有資料集中儲存於單一 SQLite 檔案（預設 `data/wasat.db`），啟動時強制執行：
- `PRAGMA journal_mode=WAL;`
- `PRAGMA foreign_keys=ON;`
- `PRAGMA busy_timeout=5000;`

*(註：高頻 15 秒一次的宿主機在席心跳存於記憶體 `PresenceTracker`，**不每 15 秒寫入 SQLite**，避免無謂 SSD 寫入放大與資料庫鎖競爭；僅在設定變更或微休息觸發／核銷時寫入 SQLite。)*

### 3.1 核心資料表（Phase 1 + Phase 2A + M13A/B/C）

| 資料表 | 用途 | 關鍵欄位 |
| :--- | :--- | :--- |
| `app_settings` | 系統與全域設定（含功能模組開關：`feature_habits_enabled`、`feature_proactive_enabled`、`feature_reviews_enabled`、`feature_diary_enabled`；主動陪伴與 Worker 設定、`proactive_desk_whitelist_keywords`；Discord 設定；Google OAuth 與雙向同步設定；M11B 語意記憶設定：`semantic_memory_enabled`、`semantic_auto_recall_enabled`、`semantic_auto_recall_top_k`、`semantic_auto_recall_min_score`、`embedding_source_mode`、`embedding_provider_id`、`embedding_model`、`embedding_custom_base_url`、`embedding_custom_api_key`（加密）、`semantic_last_indexed_at`、`semantic_last_error`；M13A `chat_bubble_split_enabled`；M13B-1 `consolidation_enabled`、`consolidation_last_run_at`、`consolidation_watermark_msg_id`、`consolidation_cooldown_hours`、`consolidation_min_new_messages`；以及 **M13C 微休息與在席設定鍵：`break_engine_enabled`、`presence_host_enabled`、`break_micro_interval_min` (預設 `20`)、`break_micro_duration_sec` (預設 `20`)、`break_long_interval_min` (預設 `60`)、`break_long_duration_sec` (預設 `300`)、`break_idle_pause_sec` (預設 `120`)、`break_idle_reset_sec` (預設 `300`)、`break_snooze_min` (預設 `5`)、`break_pause_during_fullscreen` (預設 `"false"`)、`break_pause_during_pomodoro` (預設 `"false"`)、`break_pause_during_away_schedule` (預設 `"true"`)、`break_notify_discord` (預設 `"false"`)**） | `key` (PK), `value` (TEXT), `is_secret` (BOOL, 加密存放), `updated_at` |
| `llm_providers` | 命名 LLM 供應商設定檔 | `id` (PK), `name` (UNIQUE), `provider_mode`, `base_url`, `api_key_encrypted`, `default_model`, `cached_models_json`, `is_active`, `created_at`, `updated_at` |
| `personas` | 人設 Markdown（支援完整 CRUD） | `id` (PK), `name`, `content_md`, `is_active`, `updated_at` |
| `conversations` | 對話執行緒（`channel="main"` 代表 Web/Discord 共享之每日主對話；保留 `web`/`discord`/`cubic` 舊資料相容） | `id` (PK), `title`, `channel` (`main`/`web`/`discord`/`cubic`), `is_archived` (INT DEFAULT 0), `created_at`, `updated_at` |
| `messages` | 對話訊息與工具紀錄（每輪回覆維持 1 筆，不受分段氣泡膨脹影響） | `id` (PK), `conversation_id` (FK), `role`, `content`, `tool_calls_json`, `created_at` |
| `messages_fts` | **FTS5 全文檢索虛擬表** | 以 Trigger 與 `messages.content` 同步（`trigram` tokenizer；1–2 字 CJK 自動降級 `LIKE`） |
| `user_profile_facts` | **第 1 層記憶：核心事實、偏好、承諾與界限** | `id` (PK), `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id` (NULLABLE), `updated_at`, `fact_type` (`fact`\|`preference`\|`commitment`\|`boundary`, DEFAULT `'fact'`), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'user_explicit'`), `confidence` (REAL DEFAULT 1.0), `status` (`active`\|`superseded`\|`expired`, DEFAULT `'active'`), `evidence_quote` (TEXT NULL), `expires_at` (TEXT NULL) |
| `diary_entries` | **第 2 層記憶：每日筆記、自動日誌與獨立頁邊批註** | `id` (PK), `entry_date`, `title`, `mood`, `content`, `tags_json`, `source` (`web`\|`discord`\|`agent`\|`auto_digest`), `created_at`, `updated_at`, `agent_feedback` (TEXT NULL), `feedback_updated_at` (TEXT NULL) |
| `diary_fts` | 日記 FTS5 全文檢索虛擬表 | 以 Trigger 與 `diary_entries(title, content)` 同步（1–2 字 CJK 自動降級 `LIKE`） |
| `memory_briefs` | **第 3 層記憶：近期處境與生活脈絡簡報** | `id` (PK), `brief_md` (TEXT), `watermark_message_id` (INT), `signals_processed` (INT DEFAULT 0), `created_at` (TEXT) |
| `people_entities` | **第 4 層記憶：人物與關係檔案** | `id` (PK), `name` (TEXT UNIQUE), `aliases_json` (TEXT DEFAULT `'[]'`), `relationship` (TEXT DEFAULT `''`), `summary` (TEXT DEFAULT `''`), `notes` (TEXT DEFAULT `''`), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'auto_inferred'`), `updated_at` (TEXT) |
| `relationship_policies` | **第 5 層記憶：做夢產物「該怎麼對待你」相處策略** | `id` (PK), `policy_key` (TEXT UNIQUE), `category` (`banter`\|`warmth`\|`style`\|`boundary`), `instruction` (TEXT), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'auto_inferred'`), `confidence` (REAL DEFAULT 0.7), `active` (INT DEFAULT 1), `updated_at` (TEXT) |
| `interaction_signals` | **隱式反饋與交互元資料** | `id` (PK), `signal_type` (`discord_reaction`\|`reply_latency`\|`notification_ack`), `message_id` (INT NULL), `discord_message_id` (TEXT NULL), `signal_value` (TEXT), `context_snippet` (TEXT DEFAULT `''`), `processed` (INT DEFAULT 0), `created_at` (TEXT) + `idx_signals_processed_created(processed, created_at)` |
| `forgotten_tombstones` / `forget_plans` | **不可逆雜湊防寫回墓碑與兩階段遺忘計畫（M13B-2 已落地）** | 儲存不可逆 SHA-256 雜湊與兩階段唯讀盤點暫存計畫（零明文原文，定義於 `core/schema_ddl_memory.py`） |
| `schedule_items` | 排程、待辦、提醒與時間線事件（與 Google Calendar & Tasks 雙向同步） | `id` (PK), `kind` (`schedule`/`todo`/`reminder`), `title`, `description`, `category`, `start_at`, `end_at`, `status` (`pending`/`done`/`cancelled`), `remind_at`, `max_delay_hours`, `notified_at`, `created_at` |
| `pomodoro_sessions` | 番茄鐘紀錄（同步寫入時間線） | `id` (PK), `task_title`, `duration_sec`, `elapsed_sec`, `status`, `started_at`, `ended_at` |
| `transaction_drafts` | 記帳待確認草稿（HITL，Web 與 Discord 共用） | `id` (PK), `conversation_id` (NULLABLE), `title`, `amount`, `currency`, `tx_type`, `source_name`, `destination_name`, `category`, `tags_json`, `tx_date`, `status`, `firefly_tx_id`, `created_at`, `updated_at` |
| `habits` | 習慣追蹤定義（支援每日與每週彈性目標及截止日） | `id` (PK), `name` (UNIQUE), `icon`, `color`, `unit`, `target_per_day` (INT DEFAULT 1), `frequency_type` (`daily`\|`weekly`, DEFAULT `'daily'`), `target_per_week` (INT NULL), `end_date` (`YYYY-MM-DD` NULL), `archived` (INT DEFAULT 0), `created_at` |
| `habit_logs` | 每日習慣打卡紀錄 | `id` (PK), `habit_id` (FK → `habits.id` ON DELETE CASCADE), `log_date` (`YYYY-MM-DD`, 當地時區), `count`, `note`, `created_at` |
| `proactive_rules` | 人設主動陪伴與定期回顧規則 | `id` (PK), `name`, `rule_type`, `trigger_type`, `interval_minutes`, `time_of_day`, `day_of_week`, `day_of_month`, `cron_expr`, `prompt_hint`, `enabled`, `last_triggered_at`, `created_at`, `updated_at`, `desk_only` (INTEGER NOT NULL DEFAULT 0；`hydration` 預設為 `1`) |
| `external_sync_links` | 外部日曆與任務雙向映射表 | `id` (PK), `entity_type` (`schedule_item`/`habit`), `local_item_id`, `provider` (`google_calendar`/`google_tasks`), `external_id`, `external_etag`, `last_synced_at`, `UNIQUE(entity_type, local_item_id, provider)` + `idx_ext_sync_provider_ext_id` |
| `monthly_reports` | 月度自動總結報表快照 | `id` (PK), `report_month` (`YYYY-MM`, UNIQUE), `metrics_json`, `summary_md`, `generated_at`, `pushed_at` |
| `memory_embeddings` | **L2 語意向量記憶表（支援任意維度與雙引擎檢索）** | `id` (PK), `source_type` (`message`\|`diary`), `source_id` (INT), `conversation_id` (INT NULL), `content_preview` (TEXT), `model_name` (TEXT), `dimensions` (INT), `embedding_blob` (BLOB, packed float32), `created_at` (TEXT), `UNIQUE(source_type, source_id)` + `idx_mem_emb_model_dim(model_name, dimensions)` + `idx_mem_emb_conv(conversation_id)` |
| `notifications` | **獨立通知中心與履約統計表（M13C 支援 `source_type='break'`）** | `id` (PK), `source_type` (`proactive`\|`reminder`\|`monthly_report`\|`system`\|**`break`**), `source_id` (INT NULL), `title` (TEXT), `message` (TEXT), `avatar_mood` (TEXT DEFAULT `'happy'`), `status` (`pending`\|`done`\|`dismissed`\|`expired`, DEFAULT `'pending'`), `ack_channel` (TEXT NULL: `web`\|`discord`\|`cubic`\|`system`), `created_at` (TEXT), `expires_at` (TEXT NULL), `responded_at` (TEXT NULL) + `idx_notifications_status_created(status, created_at)` |

---

## 4. API 與 WebSocket 契約規範（Contracts）

### 4.1 REST API 端點總覽（前綴 `/api/v1`）

| 模組 | 方法與路徑 | 功能說明 |
| :--- | :--- | :--- |
| **Health** | `GET /health` | 服務健康狀態、`env`（`development`/`production`）、脫敏 `firefly_target`、Firefly 連線狀態、已連線終端數量 |
| **Settings** | `GET /settings` / `PUT /settings`<br>`POST /settings/test-llm` / `POST /settings/test-firefly` | 讀取（API Key 遮罩）與更新系統設定（含 `feature_diary_enabled`、`chat_bubble_split_enabled`）及連通性測試 |
| **LLM Providers** | `GET/POST /settings/providers` · `PUT/DELETE /settings/providers/{id}` · `POST /settings/providers/{id}/activate`<br>`POST /settings/providers/fetch-models` · `POST /settings/providers/import-litellm-yaml` | 命名供應商 CRUD、切換啟用、`/v1/models` 探測與 LiteLLM YAML 安全匯入 |
| **Notifications** | `GET /notifications?status=all\|pending\|done\|dismissed\|expired&limit=30`<br>`POST /notifications/{id}/ack`<br>`GET /notifications/stats?days=30` | 查詢獨立通知清單與未處理數、單筆標記 `done`（做了）或 `dismissed`（沒做）並同步清除 Cubic/Toast、以及 30 天通知履約率統計 |
| **Presence & Breaks (M13C 新增)** | `POST /presence/heartbeat`<br>`GET /presence/status`（含 `host_connected` 與牆鐘即時累計/倒數）· `PUT /presence/config`<br>`POST /presence/break/action`（`done` \| `snooze` \| `skip`）<br>`POST /presence/break/trigger`（開發／手動試跑測試） | 接收宿主機／瀏覽器雙軌獨立槽位在席心跳（60s 內 `host_agent` 嚴格優先）、查詢在席與連續久坐倒數、讀寫微休息與健康優先暫停開關，以及完成／延後／略過當次休息 |
| **Finance** | `GET /finance/options` · `GET /finance/summary?range=today\|month&currency=`<br>`POST /finance/transactions` · `GET /finance/transactions/recent?limit=10` · `DELETE /finance/transactions/{tx_id}` | 帳戶/幣別/分類/標籤選項、依幣別摘要、手動記帳、近期交易查詢與一鍵刪帳 |
| **Finance Drafts** | `GET /finance/drafts?status=pending&conversation_id=` · `POST /finance/drafts`<br>`POST /finance/drafts/{id}/confirm` · `POST /finance/drafts/{id}/cancel` | 指定會話待確認草稿（自動過濾封存/過期草稿）、建立草稿（含幣別繼承、後綴正規化與 `tags`）、確認覆寫寫入 Firefly 或取消 |
| **Agent** | `POST /agent/chat`（回應附 `bubbles: list[str]`）<br>`GET /agent/conversations/daily` · `POST /agent/conversations/daily/rotate`<br>`GET /agent/conversations?include_archived=false` · `GET/PATCH/DELETE /agent/conversations/{id}`<br>`GET/POST /agent/personas` · `PUT/DELETE /agent/personas/{id}`<br>`GET /agent/memory/profile` · `PATCH/DELETE /agent/memory/profile/{id}`<br>`GET /agent/memory/search?q=&limit=10` | SSE 對話串流（分段氣泡、單輪多草稿、滑動視窗、可選自動語意召回、昨日前情提要、五層記憶注入）、每日共享主會話輪替、人設 CRUD、L1 畫像管理與 Hybrid 混合檢索 |
| **Semantic Memory** | `GET /agent/memory/semantic/status` · `PUT /agent/memory/semantic/config`<br>`POST /agent/memory/semantic/test` · `POST /agent/memory/semantic/reindex` · `DELETE /agent/memory/semantic/index` | 語意記憶狀態與引擎偵測、設定、探測維度、重建與清空索引 |
| **Memory Consolidation & Forget (M13B-1/2)** | `GET /memory/consolidation/status` · `POST /memory/consolidation/run`（支援 `force=true`）<br>`GET /memory/consolidation/overview`<br>`/memory/consolidation/{people,policies,export}`<br>`/memory/consolidation/forget/{plan,execute}` · `GET /memory/consolidation/tombstones` | L4 做夢覆盤狀態／觸發／總覽、人物檔案與相處策略 CRUD、Markdown 記憶匯出，以及兩階段安全遺忘與不可逆墓碑查詢 |
| **Scheduler** | `GET/POST/PATCH/DELETE /scheduler/items`<br>`GET /timeline?view=day\|week\|month&date=YYYY-MM-DD`<br>`POST /scheduler/pomodoro/start\|pause\|resume\|stop` · `GET /scheduler/pomodoro/current` | 排程/待辦/提醒 CRUD（附 `synced_providers`，支援 `emit_event`）、時間線聚合與 UTC 牆鐘番茄鐘控制 |
| **Habits** | `GET/POST /habits` · `PATCH/DELETE /habits/{id}`<br>`POST /habits/{id}/log` · `DELETE /habits/logs/{log_id}` · `GET /habits/heatmap?days=365&habit_id=` | 每日與每週彈性習慣 CRUD、打卡/撤銷、Streak 與 365 天熱力圖 |
| **Diary** | `GET /diary?month=YYYY-MM&q=&mood=` · `POST /diary` · `GET/PATCH/DELETE /diary/{id}`<br>`POST /diary/{id}/feedback` | 日記月份列表、關鍵字/心情篩選、完整 CRUD 與獨立人設頁邊批註（不改動原文） |
| **Reports** | `GET /reports/monthly` · `GET /reports/monthly/{month}` · `POST /reports/monthly/{month}/generate` | 歷史月報清單、查詢指定月份報表與即時重算 |
| **Proactive** | `GET/PUT /proactive/config`（含 `desk_whitelist_keywords`）<br>`GET/POST /proactive/rules` · `PATCH/DELETE /proactive/rules/{id}`（含 `desk_only`）· `POST /proactive/rules/{id}/trigger` | 主動陪伴全域設定、情境靜默設定、日/週/月陪伴與回顧規則 CRUD 與試跑端點（靜默時回傳具體 `skipped_reason`） |
| **Discord** | `GET /channels/discord/status` · `PUT /channels/discord/config`<br>`POST /channels/discord/start` · `POST /channels/discord/stop` · `POST /channels/discord/test-notify` | Discord Bot 執行狀態、加密設定、免重啟即時開關與測試推播 |
| **Google Sync** | `GET /integrations/google/status` · `PUT /integrations/google/config`<br>`GET /integrations/google/auth-url?redirect_uri=` · `GET /integrations/google/callback`<br>`POST /integrations/google/disconnect` · `POST /integrations/google/sync-now?direction=both\|push\|pull` | Google OAuth 2.0 授權、雙向同步設定與手動即時推送／拉取／雙向同步 |
| **Cubic** | `GET /cubic/status` / `POST /cubic/simulate` | 查看已連線終端（虛擬/實體）並支援手動觸發測試畫面 |

---

### 4.2 Cubic 終端 WebSocket 協議契約（`/ws/cubic`）

> **核心原則**：本協議由 **網頁虛擬模擬器（`VirtualCubic`）** 與 **Phase 2B 實體 HoloCubic（320$\times$240, Lua + LVGL）** 100% 共用。  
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

#### B. 伺服器狀態推播（Server → Client，v2.7 擴充為五態）

所有推播採用統一外殼，依 `state` 切換畫面：

```json
{
  "type": "state_update",
  "state": "IDLE | FINANCE_POPUP | POMODORO | AGENT_NOTIFY | BREAK_COMPANION",
  "ttl_sec": 12,
  "timestamp": 1765369440,
  "payload": {}
}
```

- `ttl_sec`：`0` 表示持續顯示直到下一個事件；大於 `0`（例如 `12`）表示顯示 N 秒後由客戶端自動退回 `IDLE`。

**五種狀態的 `payload` 規格（硬上限保護）**：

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

5. **`BREAK_COMPANION`（M13C 新增：護眼喝水與久坐伸展陪做互動，`ttl_sec = 0`，隨倒數更新並於結束後自動歸位）**

```json
{
  "break_id": "brk-1765951200",
  "notification_id": 45,
  "break_type": "micro",
  "title": "20-20-20 護眼喝水",
  "suggestion": "眺望遠方 6 公尺並喝一口溫水",
  "duration_sec": 20,
  "remaining_sec": 14,
  "progress_pct": 30,
  "avatar_action": "drink_water",
  "can_snooze": true
}
```

*(硬上限保護：`title` $\le 16$ 字元、`suggestion` $\le 48$ 字元、`avatar_action` 列舉 `drink_water | look_far | stretch | breathe`。實體與虛擬按鍵語意：短按 `HOME` → 標記「已完成 (`done`)」並回 `IDLE`；短按 `RIGHT` → 延後 `snooze_min` 分鐘；短按 `LEFT` → 略過本次 (`skip`)。)*

#### C. 客戶端按鍵與確認回傳（Client → Server）

```json
{
  "type": "key_event",
  "key": "LEFT | RIGHT | UP | DOWN | HOME",
  "action": "SHORT | LONG"
}
```

- **預設按鍵語意**：`LEFT`/`RIGHT` 手動切換檢視頁（`BREAK_COMPANION` 下分別為略過與延後）、`HOME`（短按）立即關閉彈窗回 `IDLE`（`BREAK_COMPANION` 下標記已完成）、`UP`/`DOWN` 在番茄鐘頁控制暫停/繼續或在通知頁標記已讀。
- **實體長按防抖（Phase 2B）**：Lua 端僅在 `key.LONG_START` 發送一次 `"LONG"`，忽略每 200ms 重複觸發的 `key.LONG_REPEAT` 與 `key.LONG_END`。

#### D. 心跳機制

- Client 每 `30s` 發送 `{"type": "ping"}`，Server 回覆 `{"type": "pong", "timestamp": ...}`；斷線時 Client 採指數退避重連（1s → 2s → 5s → 最大 15s）。

#### E. 即時同步與防重複彈窗規範

1. **IDLE 時鐘與下一日程自動刷新**：後端 `cubic_gateway/hub.py` 每 10 秒檢查變動並廣播（僅取未來未結束之 `next_event` 與 `notifications` 待處理數），前端 `IdleView.tsx` 補上本地每秒刷新備援。
2. **番茄鐘 1 秒即時倒數同步**：後端 `scheduler/pomodoro.py` 以真實 UTC 牆鐘計算並每 1 秒透過 `EventBus` 發佈 `PomodoroUpdatedEvent`。
3. **瞬態狀態 TTL 後端歸位 ＋ 跨通道回覆／核銷／休息事件聯動**：收到 `NotificationAckedEvent` 或 `UserRepliedEvent` 或超過 `ttl_sec` 即自動將 `AGENT_NOTIFY` 歸位 `IDLE`；收到 `BreakTriggeredEvent` / `BreakUpdatedEvent` / `BreakEndedEvent` 時即時切換、更新倒數與結束 `BREAK_COMPANION`；前端 `useCubicStore` 以 `dismissedNotifyTimestamp` 去重杜絕切頁重複彈窗。
4. **前端全域持久 WebSocket 連線**：掛載於最頂層 `App.tsx`。

---

## 5. 前端架構設計（`frontend/`）

前端採用 **Vite ＋ React 18+ ＋ TypeScript（嚴格模式）＋ Tailwind CSS ＋ Recharts ＋ Zustand ＋ lucide-react**，打包為純靜態 SPA。**頂部導覽列維持精簡 5 格**（`Dashboard` / `Agent` / `Timeline` / `Habits` / `Settings`），右側為「🔔 通知中心」圖示按鈕與下拉抽屜；所有彈出抽屜（`NotificationDrawer`）與編輯彈窗（`MemoryEditModal`）一律使用 React **`createPortal(..., document.body)`** 渲染，徹底避免受到父層 `backdrop-blur` 或 `overflow` 剪裁破版。

### 5.1 目錄結構

```text
frontend/src/
├── main.tsx
├── App.tsx                         # 路由、全域版面、頂層 /ws/cubic 持久連線、環境模式同步與主動陪伴浮動 Toast
├── api/
│   ├── client.ts                   # 統一 fetch / 錯誤攔截 / BaseURL 封裝
│   ├── finance.ts                  # 記帳、帳戶/幣別/分類/標籤選項、近期交易刪除與會話隔離草稿 API
│   ├── agent.ts                    # 對話 SSE 串流、每日共享主對話輪替、會話管理、人設 CRUD、L1 記憶與 Hybrid 檢索 API
│   ├── notifications.ts            # /api/v1/notifications/* 通知清單、核銷與履約統計 API
│   ├── presence.ts                 # (M13C 新增) /api/v1/presence/* 封裝（含瀏覽器備援心跳）
│   ├── consolidation.ts            # /api/v1/memory/consolidation/* 做夢狀態、觸發、實體 CRUD、匯出與安全遺忘 API
│   ├── semanticMemory.ts           # 語意記憶狀態、設定、測試維度、補建/重建與清空索引 API
│   ├── scheduler.ts                # 排程、時間線（含 synced_providers 與 is_all_day）與番茄鐘 API
│   ├── habits.ts                   # 習慣 CRUD（含每日/每週目標與 end_date）、打卡與熱力圖 API
│   ├── diary.ts                    # 日記清單、篩選、CRUD 與 requestDiaryFeedback(id) 頁邊批註 API
│   ├── reports.ts                  # 月度報表查詢與即時產生 API
│   ├── proactive.ts                # 主動陪伴設定（含 desk_whitelist_keywords）、規則 CRUD（含 desk_only）與立即試跑 API
│   ├── discord.ts                  # Discord Bot 狀態、設定、即時啟停與測試推播 API
│   ├── google.ts                   # Google OAuth 授權、雙向開關、拉取間隔與立即雙向同步 API
│   ├── settings.ts                 # 全域設定、功能模組開關、命名 LLM 供應商 API
│   └── cubicWs.ts                  # /ws/cubic WebSocket Client（含指數退避重連與 30s 心跳）
├── stores/
│   ├── useCubicStore.ts            # 虛擬終端即時狀態（五態）、全域連線狀態、TTL 倒數與 dismissedNotifyTimestamp 去重
│   └── useAppStore.ts              # 系統設定狀態、主題、appEnv (DEV/PROD) 與功能模組開關狀態
├── components/
│   ├── layout/                     # Navbar (含 🔔 通知中心紅點), NotificationDrawer (M13C 修復 BUG-014：改採 createPortal), StatusBadges, ProactiveToast
│   ├── finance/                    # QuickExpenseForm, TagSelector, CategoryDonutCard, RecentTransactionsCard
│   ├── agent/                      # AgentChatArea, AgentDiarySection, ChatMessageBubble (支援 ||| 分段氣泡), ConversationSidebar, AgentChatInput, DraftConfirmCard, AgentMemoryPanel, ProfileFactCard, PersonaEditorModal
│   ├── memory/                     # (M13B-2 落地 + M13C 修復) MemoryEditModal (M13C 修復 BUG-015：createPortal 多行編輯視窗), MemoryEntitiesSection, MemoryPeopleList 等記憶與做夢中心元件
│   ├── diary/                      # DiarySidebar, DiaryWorkspace (顯示「自動日誌」徽章與獨立「💬 夥伴批註反饋」框及「✨ 請夥伴看看」鈕)
│   ├── timeline/                   # TimelineCharts, TimelineTodoList (過濾 todo/reminder + Google 同步徽章)
│   ├── reports/                    # MonthlyReportView, ReportMetricsCards
│   ├── habits/                     # HabitHeatmap, HabitCard, HabitFormModal
│   ├── settings/                   # DismissibleNoticeBanner, LlmProviderPanel, SemanticMemoryPanel, FeatureModulesPanel, ProactiveCompanionPanel, BreakPresencePanel (M13C 新增：20-20-20 微休息設定、健康優先暫停開關與隱私警示), DiscordChannelPanel, GoogleSyncPanel + GoogleSyncConfigFields + GoogleSyncActions, CubicSimulatorCard
│   └── virtual-cubic/              # 68x46mm (aspect-[68/46]) 虛擬 HoloCubic 模擬器
│       ├── VirtualCubicFrame.tsx   # 外框 + 5 顆模擬實體鍵 (L/R/U/D/HOME)
│       ├── IdleView.tsx            # 待機時鐘（含本地即時同步）與下一行程
│       ├── FinancePopupView.tsx    # 今日花費、剩餘預算、4 分類圓餅圖
│       ├── PomodoroView.tsx        # 任務與即時倒數進度條
│       ├── AgentNotifyView.tsx     # 提醒與對話氣泡
│       └── BreakCompanionView.tsx  # (M13C 新增) 68x46mm 角色喝水/眺望/伸展動態陪做畫面 ＋ 倒數進度條 ＋ 完成/延後/略過快捷提示
└── pages/
    ├── DashboardPage.tsx           # 總覽：多幣別切換 + 快速記帳 + 近期交易 + Firefly 連結 + VirtualCubic
    ├── AgentPage.tsx               # 左側支援「💬 對話 / 📓 日記」切換、預設載入每日共享主對話、聊天室與記憶面板
    ├── TimelinePage.tsx            # 支援「📅 時間線與番茄鐘 / 📊 月度總結報表」子分頁切換
    ├── HabitsPage.tsx              # 每日與每週彈性習慣分組統計、打卡卡片與 52 週 GitHub 熱力圖
    └── SettingsPage.tsx            # 功能模組開關、LLM 供應商、語意向量記憶、主動陪伴、在席與微休息 (M13C)、記憶做夢中心、Discord Bot、Google 雙向同步、Firefly 與終端測試
```

### 5.2 多語系（i18n）輕量策略（防 Token 浪費原則）

- **不自製 `scan_i18n.py` 掃描腳本**。
- **前後端職責分離**：後端 API 欄位與錯誤碼維持英文、使用者資料支援 UTF-8；前端待 Phase 2.5 Web 體驗全數定型後於 M14 導入 `react-i18next`（邁向 `v1.0.0`）。

---

## 6. 基礎設施與部署架構（`infra/`）

### 6.1 兩種 Compose 檔案的明確分工與輕重選配套件支援

1. **`infra/docker-compose.dev.yml`（開發期專用）**：
   - 僅啟動隔離的 `wasat-firefly-dev`（對映本機 Port **`18080`**）與獨立資料庫 `wasat-firefly-dev-db`（Volume: `wasat_dev_firefly_db`）。
   - **完全不碰宿主機原本運行的 `firefly-iii` 容器與資料卷**。
   - 後端直接於 Conda 環境啟動熱重載：`conda activate wasat` → `uvicorn app.main:app --app-dir backend --reload --port 8000`；前端使用 `pnpm dev`。
2. **`infra/docker-compose.yml`（正式自用與開源發佈，v0.9.0+）**：
   - **輕重分離（方案 A）**：核心 `requirements.txt` 維持輕量開箱即用（含 `discord.py`、`httpx`、以及內建純 Python 餘弦向量檢索備援）；進階選配（`litellm`、`sqlite-vec>=0.1.6`）隔離於 `requirements-optional.txt` 並由 `INSTALL_OPTIONAL: ${INSTALL_OPTIONAL:-false}` 控制（預設維持輕量；需要時於 `.env` 設 `INSTALL_OPTIONAL=true` 後重建即可）。
   - 預設啟動 `wasat-backend`（僅對容器內網 `expose: ["8000"]`，不佔用宿主機 Port `8000`；掛載 `../data:/app/data` 與 `../.env:/app/.env:ro`）與 `wasat-frontend`（Port `3000` / Nginx 反向代理 `/api` 與 `/ws` 至後端）。
   - 透過 `extra_hosts: ["host.docker.internal:host-gateway"]` 確保容器內的後端可直接連線至宿主機既有的 Firefly III、本機 Ollama 或 LiteLLM Proxy。
   - 透過 `profiles: ["with-firefly"]` 選配啟動內建 Firefly III。
3. **宿主機在席代理（M13C，選配）**：
   - 宿主機可選執行 `python tools/presence_agent.py`（或 Windows 無視窗 `pythonw tools/presence_agent.py`）連入本機 `http://127.0.0.1:3000` 回報在席與全螢幕狀態。

### 6.2 跨平台路徑、忽略清單與環境變數規範

- Python 一律使用 `pathlib.Path`，嚴禁硬編碼反斜線 `\` 或磁碟機代號（如 `C:\`）。
- **`.gitignore` 與 `.dockerignore` 錨定規則**：根目錄的 OpenClaw 個人檔案必須嚴格寫為 `/USER.md`、`/DREAMS.md`、`/memory/`，防止誤忽略 `frontend/src/components/memory/` 原始碼。
- 敏感憑證僅存於 `.env`（不入 Git）或透過 `core/security.py` 加密後存於 SQLite；回傳前端一律遮罩；前端表單禁止預填遮罩值覆蓋既有密鑰。

---

## 7. Phase 2A / 2.5 擴充契約（M7–M13B 已完成；v2.7 詳定 M13C）

### 7.1 Milestone 7–13B（已完成，`v0.9.0`，106/106 pytest 全過）
- **M7–M12.1**：習慣追蹤（每日/每週與截止日）、主動陪伴、Discord Bot（6 指令、HITL 按鈕、隔離多筆草稿）、Google 雙向增量同步（防迴圈）、可選日記、月報（含 1 號 09:00 與晚開補跑）、時間感與牆鐘番茄鐘修復（`BUG-006`～`009`）。
- **M11B (`v0.7.0`)**：選配語意向量記憶（雙模式 OpenAI 相容 Embedding、雙引擎 `sqlite-vec`/Python 餘弦、Hybrid RRF、可開關自動語意召回 Top-3）。
- **M13A / M13A.1 (`v0.8.0` / `v0.8.1`)**：獨立通知中心與 30 天履約統計、Discord `#notify`/`#chat` 分流與記帳卡搬家、活人分段氣泡、Web/Discord 共享每日主對話（開機＋04:00 換日自動封存與昨日前情延續）、時間戳回音／HoloCubic 過期行程修復、帳戶 `(TWD)` 後綴正規化（`BUG-010`）與防複讀守則（`BUG-011`）。
- **M13B-1 & M13B-2 (`v0.9.0`)**：選項 B ＋ L1 規則聯動桌前提醒靜默守衛、五層記憶底座、日記自動草稿與獨立頁邊批註、Discord Emoji Reaction 隱式反饋、L4 雙通道夜間做夢覆盤（`CONSOLIDATION_LOCK`＋4 小時冷卻）、兩階段安全遺忘管線與不可逆 SHA-256 墓碑，以及前端「記憶與做夢中心」與 Markdown 匯出。

### 7.2 Milestone 13C — 實測 Bug 修復（`BUG-012`～`015`）＋ 宿主機在席感知 ＋ 醫學實證 Stretchly 微休息引擎 ＋ HoloCubic `BREAK_COMPANION`（本次執行）

1. **四項實測體感修復（`BUG-012` ～ `BUG-015`）**：
   - **`BUG-012`**：空白新對話不撈跨會話殭屍草稿 ＋ 同會話重開自動取消舊無效草稿（並過濾封存或逾 24 小時草稿）。
   - **`BUG-013`**：`bubbles.py` 補上程式碼塊／清單／表格安全的 `\n\n` 空行備援切分 ＋ `history.py` 近 3 輪 `assistant` 保留 `|||` 格式防風格退化。
   - **`BUG-014`**：`NotificationDrawer.tsx` 改 `createPortal(..., document.body)` 根治透明剪裁破版。
   - **`BUG-015`**：新增 `MemoryEditModal.tsx`（`createPortal` + 多行 `<textarea>`）取代相處策略、人物與 L1 窄欄單行編輯。
2. **零依賴本機在席代理（`tools/presence_agent.py`）**：
   - 僅使用 Python 標準庫，每 15 秒送出 `POST /api/v1/presence/heartbeat`（`{device_id, os_type, idle_sec, is_fullscreen, source: "host_agent"}`）。
   - **Windows（Tier-1 實測保證）**：透過 `ctypes` 呼叫 `user32.GetLastInputInfo()`（只讀閒置秒數，零鍵盤側錄）與 `shell32.SHQueryUserNotificationState()`（偵測全螢幕遊戲／影片／簡報）。
   - **macOS / Linux（Best-effort 備援＋Mock 測試覆蓋）**：macOS 呼叫 `ioreg -c IOHIDSystem` 解析 `HIDIdleTime`；Linux 依序嘗試 `xprintidle` 或 `libXss.so.1`（皆失敗時優雅回報不崩潰）。
   - 若使用者未啟動本機腳本，網頁開啟期間提供輕量瀏覽器活動備援（`source: "browser"`），並永遠搭配 Google 日曆外出行程檢查。
3. **醫學實證微休息引擎（`backend/app/presence/`）**：
   - 預設採 **20-20-20 護眼法則**（每 `20` 分鐘微休息 `20` 秒喝水／眺望 6 公尺遠處）＋ **每小時起身伸展**（每 `60` 分鐘長休息 `5` 分鐘），全部參數於設定頁自由調整。
   - **自然離席自動保護**：`idle_sec >= 120s` 暫停累計久坐時間；`idle_sec >= 300s`（或超過 60 秒無心跳視為關機／離席）自動歸零累計時間，回座後重新計算。
   - **健康優先獨立可選暫停開關**：
     * `break_pause_during_fullscreen`（預設 **`false`**，讓健康優先於遊戲／影片，想開啟防打擾時可自勾）
     * `break_pause_during_pomodoro`（預設 **`false`**，預設不因長專注犧牲護眼喝水，需要嚴格心流時可自勾）
     * `break_pause_during_away_schedule`（預設 **`true`**，結合 M13B-1 行程守衛，外出打球／爬山／吃飯自動靜默）
   - 觸發時寫入 `notifications(source_type='break')`、廣播 `BreakTriggeredEvent` 驅動 HoloCubic / `VirtualCubic` 進入 **`BREAK_COMPANION`** 倒數陪做畫面；支援完成（`done`）、延後（`snooze` 預設 5 分鐘）與略過（`skip`），履約紀錄直接匯入通知統計與夜間做夢覆盤。
4. **透明隱私警示（可隱藏）**：
   - `BreakPresencePanel.tsx` 複用既有的 `DismissibleNoticeBanner.tsx`，清楚說明「本機腳本僅讀取作業系統閒置秒數與是否全螢幕，絕不側錄鍵盤文字、滑鼠座標或螢幕畫面，且僅傳送至本機 Docker」，並附 Windows 一行啟動／背景靜默執行說明，勾選後可隱藏並隨時重開。

### 7.3 後續排程（M14 / 選配番外）
- **M14**：前端 `react-i18next` 多語系語料提取（開源發佈 `v1.0.0`）。
- **選配番外（由開發者自行擴充或後續評估）**：獨立前置 Decision 模型外掛、發票多模態辨識（`wasat-vision`）。