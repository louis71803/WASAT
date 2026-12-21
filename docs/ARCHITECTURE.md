# W.A.S.A.T. 系統架構設計書（Architecture Specification）

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **版本**：v2.10（完整無刪減整併版：保留 v2.1–v2.9 全部 Phase 1 / Phase 2A / M13A–M14A 規格、資料表欄位、REST 查詢參數、`/ws/cubic` 硬上限與前後端完整目錄樹，記錄 `v0.12.0` / M14A 已落地項目，並正式詳定 **Milestone 14B (`v0.13.0`)「選配 Decision 決策閘門（Gate 1 對話前置多域分流與讀空氣 ＋ Gate 2 安全遺忘確認鎖 ＋ Gate 3 語意桌前靜默與零阻塞快取）」** 完整架構契約）  
> **基準文件**：`docs/PROJECT_BLUEPRINT.md` (v1.3)、`docs/REFERENCE_AUDIT.md`、`docs/PHASE2A_ROADMAP.md`、`docs/M13B_PLAN.md`、`docs/M13C_PRESENCE_AND_DECISION_PLAN.md`、`docs/UNIFIED_MODEL_HUB_PROPOSAL.md`、`docs/M14A_PLAN.md`、`docs/M14B_PLAN.md`  
> **適用對象**：開發者、開源貢獻者，以及協作 AI（OpenClaw / Antigravity）

---

## 1. 架構總覽與模組依賴規則

W.A.S.A.T. 採用 **「模組化單體後端（Modular Monolith）＋ 內部事件匯流排（EventBus）＋ 純 SPA 前端 ＋ 反向 WebSocket 硬體閘道」** 架構。這能在保持單一專案好部署的同時，徹底杜絕跨模組循環依賴與義大利麵程式碼。

### 1.1 端到端資料流圖

```text
[Web Dashboard / PDF Split]  [Host presence_agent.py]  [(P2A/2.6) Discord Img/PDF]  [(P2A) Google]  [(P2B) HoloCubic]
       | REST / SSE / WS         | HTTP Heartbeat 15s     | #chat/#notify/Attach      ^ v REST       | LAN WS
=======v=========================v========================v===========================|=|============v=============
                          FastAPI Application (backend/app)
  +---------------------------------------------------------------------------------------------------+
  |  API Routers (REST + SSE + /ws/cubic + /agent/attachments + /decision) — 僅負責驗證請求與序列化     |
  +----------+-----------------------+-------------------------+--------------------------------------+
             |                       |                         |
             v                       v                         v
     +---------------+      +-----------------+      +-------------------+
     | agent/        |      | scheduler/      |      | finance/          |
     | - Loop & Lock |----->| - APScheduler   |      | - Firefly Adapter |---> Firefly III
     | - VisionBridge|----->| - Pomodoro Tick |      | - Draft & Update  |     (REST API)
     | - ToolSelector|----->| - Timeline CRUD |      +---------+---------+
     | - Attachments |----->| diary/ habits/  |                |
     | - 5-Layer Mem |----->| notifications/  |      +---------+---------+
     | - Safe Forget |      +--------+--------+      | presence/ (M13C)  |
     +---+---+-------+               |  ^ (Pull)     | - Host Heartbeat  |
         |   |                       |  |            | - Break Engine    |
         |   v                       |  |            | - O(1) Cache Read |
         | +---------------+         |  |            +---------+---------+
         | | decision/     |         |  |                      v
         | | (M14B Gate1-3)|         v  |                      v
         | +-------+-------+  +-----------------------------------------------+
         v         v          |     core/ (EventBus + ScheduleVerdictCache)   |
     +---------------+        +-------+---------------+---------------+-------+
     | llm/ (M13D/14)|                |               |               |
     | - Role Router |                v               v               v
     |   chat/worker |        +--------------+ +-------------+ +---------------------+
     |   embed/vis/  |        | cubic_gateway| | proactive/  | | integrations/google |
     |   decision    |        | - 5-State Hub| | reports/    | | - Push (EventBus)   |
     +---------------+        | - BREAK_COMP | | memory_     | | - Pull (APScheduler)|
                              | - Ack -> IDLE| | consolid.   | +---------------------+
                              |              | | discord/    |
                              +--------------+ +-------------+
```

### 1.2 嚴格模組依賴矩陣（防循環引用）

| 模組 | 允許依賴的內部模組 | 嚴格禁止依賴 |
| :--- | :--- | :--- |
| `core/` | 無（最底層基礎設施，含 `locks.py` 跨模組共享鎖、`schedule_verdict_cache.py` 純記憶體快取） | 禁止 import 任何業務模組 |
| `llm/` | `core/`（含 `embedding_client.py` 呼叫 OpenAI 相容 `/embeddings`、`roles.py` 統一五角色解析、`text_utils.py`） | `agent/`, `decision/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `decision/` *(M14B 新增)* | `core/`, `llm/`（OpenAI 相容超短 JSON 決策閘門、訂閱 `ScheduleDeskVerdictRequestedEvent` 背景預熱快取） | `agent/`, `proactive/`, `presence/`, `finance/`, `scheduler/`, `habits/`, `diary/`, `notifications/`, `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/` |
| `notifications/` (P2.5) | `core/`（可向 `EventBus` 發佈 `NotificationAckedEvent`） | `agent/`, `llm/`, `decision/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `memory_consolidation/` |
| `finance/` | `core/`（可向 `EventBus` 發佈 `TransactionRecordedEvent`） | `agent/`, `decision/`, `cubic_gateway/`, `scheduler/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `scheduler/` | `core/`（可向 `EventBus` 發佈排程與番茄鐘事件） | `agent/`, `decision/`, `cubic_gateway/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `habits/` (P2A) | `core/`（可向 `EventBus` 發佈習慣事件） | `agent/`, `decision/`, `cubic_gateway/`, `llm/`, `finance/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `presence/` (P2.5 — M13C / M14B) | `core/`（含唯讀 `schedule_verdict_cache.py`、發佈 `BreakTriggeredEvent` / `BreakUpdatedEvent` / `BreakEndedEvent` / `ScheduleDeskVerdictRequestedEvent`、訂閱 `NotificationAckedEvent`）、`notifications/`（寫入微休息履約紀錄 `source_type='break'`）、`scheduler/`（可選檢查番茄鐘與外出行程） | `agent/`, `llm/`, `decision/`, `cubic_gateway/`, `finance/`, `habits/`, `diary/`, `proactive/`, `reports/`, `channels/`, `integrations/`, `memory_consolidation/` |
| `diary/` (P2A) | `core/`（新增/更新/刪除日記時向 `EventBus` 發佈 `MemoryIndexRequestedEvent` / `MemoryDeleteRequestedEvent`）、`llm/`（`feedback.py` 呼叫 Worker 生成獨立頁邊批註，絕不 import `agent/`） | `agent/`, `decision/`, `cubic_gateway/`, `finance/`, `scheduler/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `agent/` | `core/`（發佈 `UserRepliedEvent` 與訂閱向量索引事件）、`llm/`、`decision/`（M14B 新增：Gate 1 前置分流與 Gate 2 安全遺忘確認鎖）、`finance/`（透過 Tool）、`scheduler/`（透過 Tool）、`habits/`（透過 Tool）、`diary/`（透過 Tool）、`notifications/`（透過工具與唯讀待處理通知摘要）；內含多模態附件 `attachments.py`、`vision_bridge.py` 與 `tool_selector.py` | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/`, `presence/`（通知與外部同步一律透過 `EventBus` 發佈） |
| `proactive/` (P2A / M13C.2 / M14B) | `core/`（訂閱 `ReminderTriggeredEvent`）、`llm/`、`decision/`（M14B 新增：Gate 3 語意桌前裁決）、`agent/`（讀取人設、畫像與 L1 靜默規則）、`notifications/`（寫入獨立通知表，不污染對話串）、`scheduler/`（含進行中行程與番茄鐘守衛）、`habits/`（讀取今日未完成習慣）、`presence/`（M13C.2 新增：唯讀查詢在席狀態）、`finance/`（唯讀）、`diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/`（一律透過 `EventBus` 推播） |
| `reports/` (P2A / M14A) | `core/`（發佈 `ProactiveMessageEvent`）、`llm/`、`agent/`（讀取人設與畫像，及 M14A 唯讀讀取當月待清理附件摘要）、`notifications/`、`finance/`（唯讀）、`scheduler/`（唯讀）、`habits/`（唯讀）、`diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `memory_consolidation/`, `presence/`, `decision/` |
| `memory_consolidation/` (P2.5 — M13B) | `core/`（發佈向量索引/刪除事件）、`llm/`（背景 Worker）、`agent/`（唯讀人設/畫像/對話與寫入 L1 候選）、`diary/`、`notifications/`、`scheduler/`、`habits/`、`finance/`（唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `proactive/`, `reports/`, `presence/`, `decision/` |
| `cubic_gateway/` | `core/`（訂閱 `EventBus`，含 `UserRepliedEvent`、`NotificationAckedEvent`、`BreakTriggeredEvent`、`BreakUpdatedEvent`、`BreakEndedEvent`） | `agent/`, `llm/`, `decision/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `integrations/` (P2A) | `core/`（訂閱 `EventBus`）、`scheduler/`（拉取寫入時傳 `emit_event=False` 防迴圈）、`habits/`（唯讀帶截止日習慣） | `agent/`, `llm/`, `decision/`, `cubic_gateway/`, `channels/`, `proactive/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `channels/` (P2A / M14A) | `core/`（訂閱 `EventBus`、發佈 `UserRepliedEvent`）、`agent/`（含呼叫 `agent/attachments.py` 儲存 Discord 圖片與 PDF 附件）、`scheduler/`、`finance/`、`habits/`、`notifications/`（Discord Reaction 透過獨立 SQLite 短連線寫入 `interaction_signals`，不依賴 `memory_consolidation/`） | `cubic_gateway/`, `proactive/`, `integrations/`, `reports/`, `presence/`, `memory_consolidation/`, `decision/` |

> **設計核心**：
> 1. **連線與角色解耦（M13D）**：供應商連線池（`llm_providers`）專注管理 `base_url`、`api_key` 與 `/v1/models` 探測清單；五個業務角色（`chat` / `worker` / `embedding` / `vision` / `decision`）透過統一路由表（`llm/roles.py`）指派「哪個供應商＋哪顆模型」，徹底消滅重複設定與重複建供應商的痛點。
> 2. **多模態黃金混合與檔案治理（M14A）**：
>    - 附件實體存於 `data/attachments/YYYY-MM/`（禁止存入 SQLite BLOB，且受 `.gitignore` / `.dockerignore` 永久隔離），SQLite 僅存輕量中繼資料、`file_category`（6 類枚舉）與 `extracted_text`。
>    - 採 **方案 C（黃金混合）**：獨立 `vision` 模型先產出高精準結構化視覺摘錄與分類 → 再交由 `chat` 主模型以完整人設與工具執行記帳／排程；同模型單圖走直連 Fast Path 並具備 HTTP 400 自動降級。
>    - **30 天原檔自動清理 ＋ 釘選保護 ＋ 月報主動詢問**：未釘選（`is_pinned = 0`）附件滿 30 天後自動刪除實體檔案並永久保留 `extracted_text`；每月月報主動列出上月未釘選檔案分類清單詢問使用者是否要標記「重要不可刪」。
> 3. **選配決策閘門與 Fail-Open 零回歸鐵律（M14B 新增）**：
>    - 統一走標準 OpenAI 相容介面（`decision` 角色，4.0 秒硬逾時），完全不綁定單一廠商私有 API；未設定或逾時即瞬間 Fail-Open 退回既有全功能流程。
>    - **多輪活躍狀態鎖優先於模型猜測**：5 項 `< 1ms` SQLite/記憶體硬鎖保證待確認草稿、待執行遺忘計畫、近 6h 待處理通知、番茄鐘／前輪工具黏著與本輪附件域絕不被誤切，且 `save_user_preference` 永遠常駐。
>    - **AST 紅線與背景 tick 零阻塞**：`presence/` 絕不 import `decision/` 或 `llm/`，只從 `core/schedule_verdict_cache.py` 做 $O(1)$ 讀取並透過 `EventBus` 非阻塞預熱。
> 4. **通知與對話解耦＋在席橋接（M13A / M13C.2）**：日常主動陪伴、排程到點提醒、月報摘要與微休息履約紀錄統一寫入獨立模組 **`notifications/`**（`notifications` 資料表），由獨立通知中心與浮動 Toast 直接提供 `[✓ 做了]` / `[✕ 沒做]` 確認；護眼微休息另可經由 `proactive/break_bridge.py` 轉人設對話寫入今日共享主串。
> 5. **Discord `#notify` 與 `#chat` 職責分離（M13A / M13C.2）**：`#notify` 專職單行純通知推送（支援 Emoji 核銷）與記帳確認卡片（禁止於 `#notify` 觸發 Agent 聊天回話）；`#chat` 專職自然對話（分段氣泡輸出＋自然提及完成時自動核銷對應通知）。
> 6. **Web & Discord 每日共享主對話（M13A）**：Web 與 Discord 預設共用同一串 `channel="main"` 今日主對話；於 Docker 啟動與跨當地 04:00 換日線（且靜置 $\ge 2$ 小時）自動封存昨日對話，並在新串初期自動帶入昨日前情提要，確保畫面清爽又不斷片。
> 7. **零同步迴圈與非阻塞向量索引**：`agent/` 操作排程／習慣一律經由 `service.py` 發佈事件；`integrations/google/pull_service.py` 拉取寫入一律帶 `emit_event=False`；`diary/` 與 `agent/` 寫入向量索引皆透過 `EventBus` 以獨立短連線背景完成。
> 8. **情境靜默守衛零 Token 原則（M13B-1 / M13C.2 / M14B）**：`proactive/context_guard.py` 在呼叫 Worker LLM 之前，直接查 SQLite 進行中行程、番茄鐘狀態、`app_settings` 桌前白名單關鍵字、L1 `user_profile_facts` 的 `category='proactive'` 規則（`desk_work_keywords` / `away_schedule_keywords`），並唯讀整合 `presence/engine.py` 在席狀態；M14B 起僅對**未知灰色標題**查詢 Gate 3 並寫入快取（整場行程最多判 1 次）。
> 9. **使用者明示壓倒一切（`user_explicit > auto_inferred`）**：任何背景 L4 做夢萃取絕不可覆寫使用者親手建立或明確指定的 `user_profile_facts`、`people_entities` 與 `relationship_policies`。
> 10. **安全遺忘兩階段鐵律（M13B-2 / M13D.1 / M14B Gate 2）**：遺忘計畫須先唯讀盤點並取得使用者明確確認；執行時必先鎖定 `CONSOLIDATION_LOCK`、僅依 ID 清理、寫入不可逆雜湊墓碑（全面覆蓋做夢、向量重建與混合檢索）並驗證檢索已刷新；M14B 新增同輪禁偷跑與 Decision 客觀確認鎖（`>= 0.90`）。
> 11. **在席感測零侵入與隱私最小化（M13C）**：`tools/presence_agent.py` 採純標準庫實作，**只讀取作業系統「距上次輸入秒數 (`idle_sec`)」與「是否全螢幕 (`is_fullscreen`)」**，絕不側錄鍵盤按鍵、滑鼠座標、視窗標題或螢幕畫面；僅透過本機 HTTP POST 送往 `localhost`。
> 12. **健康優先可選開關（M13C）**：`break_pause_during_fullscreen` 與 `break_pause_during_pomodoro` 皆為獨立設定開關（**預設皆為 `false`**，確保不會因打遊戲或長時間專注而犧牲護眼與久坐健康）。

---

## 2. 後端模組設計（`backend/` ＋ `tools/`）

後端採用 **Python 3.11+（Conda 環境 `wasat` ＋ `requirements.txt`）＋ FastAPI ＋ Pydantic v2 ＋ SQLite（`aiosqlite` / SQLAlchemy 2.0 Async）**。

### 2.1 目錄與檔案職責

```text
tools/
└── presence_agent.py           # (M13C) 零外部依賴本機在席心跳代理（Windows Tier-1 ctypes 實測；macOS/Linux best-effort 備援）

backend/
├── requirements.txt            # 核心必裝套件（FastAPI, Pydantic, aiosqlite, APScheduler, httpx, openai, cryptography, pyyaml, discord.py, Pillow>=10.0.0, pypdf>=5.0.0, python-multipart）
├── requirements-optional.txt   # 重型或選配加速套件（litellm, sqlite-vec>=0.1.6；未安裝仍可由純 Python 餘弦引擎零報錯運作）
├── requirements-dev.txt        # 開發測試套件（pytest, pytest-asyncio, respx, ruff）
├── tests/                      # pytest 單元與 API 測試（全數使用記憶體 SQLite 與 Mock Firefly / Discord / Google / Embedding；含 test_repo_ignore_rules.py）
└── app/
    ├── main.py                 # 極簡 FastAPI 進入點（< 80 行紅線）
    ├── api_router.py           # 集中掛載所有模組 Routers
    ├── core/
    │   ├── lifespan.py         # FastAPI Lifespan 啟停管理（DB / 過去行程整理 / 跨日舊對話封存 / Scheduler / Proactive / MonthlyReport / MemoryConsolidation / PresenceBreakEngine / CubicHub / Discord / GoogleSync / VectorMemory）
    │   ├── locks.py            # 跨模組共享鎖（CONSOLIDATION_LOCK，避免做夢與安全遺忘併發寫入）
    │   ├── config.py           # Pydantic BaseSettings（讀取 .env，全面使用 pathlib.Path）
    │   ├── database.py         # SQLite 連線管理、WAL 模式與平滑遷移
    │   ├── schema_ddl.py       # 集中核心業務資料表與 FTS5 DDL 定義（含 notifications、memory_embeddings、message_attachments）
    │   ├── schema_ddl_memory.py # (M13B 拆出) 五層記憶、互動訊號與安全遺忘墓碑／計畫 DDL 定義
    │   ├── security.py         # Fernet 對稱加密（資料庫內敏感 API Key / Bot Token / OAuth Token / Embedding Key 加解密與遮罩）
    │   ├── events.py           # 輕量級 Async EventBus（含 UserRepliedEvent、NotificationAckedEvent、BreakTriggeredEvent、BreakUpdatedEvent、BreakEndedEvent、ScheduleDeskVerdictRequestedEvent、MemoryIndexRequestedEvent、MemoryDeleteRequestedEvent）
    │   ├── schemas.py          # 共用分頁、錯誤回應模型
    │   └── schedule_verdict_cache.py  # (M14B 新增) (schedule_id, normalized_title) 行程桌前裁決純記憶體快取
    ├── llm/
    │   ├── base.py             # LLMClient 抽象介面與統一 Message/ToolCall 型別（Message 支援選填 content_parts；M14B chat 支援選填 max_tokens / response_format）
    │   ├── text_utils.py       # (M13D.1/M14A/M14B) <think> 剝除、推理模型 400 temperature/response_format 自動重試判定與探測輔助
    │   ├── openai_client.py    # 預設路徑：官方 openai AsyncOpenAI SDK（支援本機 Ollama / LiteLLM Proxy 免 Key、多模態 content_parts 與選填 max_tokens/response_format 容錯）
    │   ├── litellm_client.py   # 進階選配：延遲載入 litellm（未安裝時優雅報錯；支援多模態 content_parts 序列化）
    │   ├── embedding_client.py # (M11B) 純 httpx 非同步呼叫標準 OpenAI 相容 POST {base_url}/embeddings（共用供應商或獨立外部 API，本機免 Key）
    │   ├── discovery.py        # 呼叫 GET {base_url}/models 探測模型清單，並解析 LiteLLM config.yaml
    │   ├── roles.py            # (M13D) 五角色模型路由解析、舊設定平滑遷移與角色獨立真實探測
    │   └── factory.py          # 統一 get_llm_client_for_role(db, role)（decision 4.0s 逾時）+ is_role_configured(db, role)（向後相容 get_llm_client_for_provider）
    ├── decision/               # (M14B 新增基礎服務層，僅依賴 core/ 與 llm/，每檔 <= 200 行)
    │   ├── __init__.py
    │   ├── schemas.py          # ToolDomain, TurnDecision, ForgetConsentVerdict, DeskScheduleVerdict, DecisionConfig
    │   ├── prompts.py          # Gate 1 (多域+記憶召回+讀空氣+附件分類)、Gate 2 (遺忘確認)、Gate 3 (桌前行程) 極簡 Prompt
    │   ├── parser.py           # <think>/fence 剝離、JSON 容錯提取、Domain 同義詞與白名單正規化
    │   ├── service.py          # 4.0s 硬逾時保護、角色啟用檢查、Gate 1/2/3 非同步裁決、記憶體診斷環形緩衝與 Fail-Open
    │   └── router.py           # /api/v1/decision/{config,recent}（三閘門獨立開關與最近 20 筆除錯紀錄）
    ├── notifications/          # (Phase 2.5 — M13A) 獨立通知中心與履約統計核心（M13C 支援 source_type='break'）
    │   ├── schemas.py          # NotificationItem, NotificationAckRequest, NotificationStatsResponse
    │   ├── service.py          # 建立通知、惰性過期結算(expired)、確認/關閉(done/dismissed)、模糊核銷與 30 天履約統計
    │   └── router.py           # /api/v1/notifications/*
    ├── presence/               # (Phase 2.5 — M13C / M14B) 宿主機在席狀態追蹤、Stretchly 節奏微休息引擎與 O(1) 行程快取查詢
    │   ├── schemas.py          # 心跳封包、在席狀態、微休息設定與操作回應模型
    │   ├── config.py           # 讀寫 app_settings 微休息與在席設定（預設 20-20-20 護眼 + 60m/5m 伸展）
    │   ├── ideas.py            # 內建醫學實證護眼喝水與久坐伸展點子庫（零 LLM 消耗）
    │   ├── away_guard.py       # (M14B) 僅做 O(1) 同步讀取 schedule_verdict_cache，未命中非阻塞發佈 ScheduleDeskVerdictRequestedEvent
    │   ├── engine.py           # 記憶體 PresenceTracker 牆鐘累計在席時間（雙軌槽位防瀏覽器覆寫）、自然離席歸零、可選暫停開關、延後/略過/完成與 EventBus 廣播
    │   └── router.py           # /api/v1/presence/*
    ├── finance/
    │   ├── client.py           # Firefly III REST API v1 非同步封裝（分頁分類/標籤查詢、轉帳、刪除、Cash Account 預設與 422/503 分流）
    │   ├── schemas.py          # 交易、草稿確認（含 tags 與 validation_warnings）、帳戶幣別選項與分類摘要模型
    │   ├── drafts.py           # 兩階段記帳草稿 CRUD（含 conversation_id 隔離、帳戶原生幣別繼承、後綴正規化，及 M13C 補齊 BUG-012 過期與重開舊草稿自動清理）
    │   ├── draft_helpers.py    # (M13C.2) 記帳草稿正規化與清理輔助
    │   ├── transactions.py     # 近期交易查詢（30 天上限、過濾初始餘額）、一鍵刪除錯帳，及 M13C.2 新增 GET/PUT 合併更新與 PATCH 已入帳交易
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
    │   ├── feedback.py         # 獨立頁邊批註生成（呼叫 worker 角色 LLM，絕不改寫使用者原文）
    │   └── router.py           # /api/v1/diary/*（含 POST /diary/{id}/feedback）
    ├── reports/                # (Phase 2A / M14A) 月度自動總結報表引擎
    │   ├── schemas.py          # 月報結構化指標（多幣別隔離財務、時間線/番茄鐘、每日/週習慣、日記心情、M14A 附件分類統計）與報表回應模型
    │   ├── aggregator.py       # 跨模組唯讀資料聚合（M14A 納入附件分類與 30 天待清理詢問清單）
    │   ├── service.py          # 呼叫 worker 角色 LLM 套用人設生成月度總結、持久化至 monthly_reports 與寫入 notifications 推播
    │   ├── scheduler.py        # 每月 1 號 09:00（使用者時區）排程 ＋ Docker 晚開啟動補跑檢查（冪等防重複）
    │   └── router.py           # /api/v1/reports/*
    ├── proactive/              # (Phase 2A / M13A / M13B-1 / M13C.2 / M13D.1 / M14B) 主動提醒、到點提醒、情境靜默守衛與錯誤診斷
    │   ├── schemas.py          # 陪伴規則（支援 interval/daily/weekly/monthly/cron、desk_only）、免打擾、桌前白名單與 Worker 設定模型
    │   ├── prompt_builder.py   # 生活上下文組裝器
    │   ├── context_guard.py    # 選項 B 桌前行程白名單 ＋ L1 規則聯動 ＋ 番茄鐘 ＋ 在席狀態 ＋ M14B Gate 3 未知標題語意裁決
    │   ├── reminders.py        # 訂閱 ReminderTriggeredEvent 轉人設提醒寫入 notifications 並發佈 ProactiveMessageEvent
    │   ├── break_bridge.py     # (M13C.2) 護眼微休息轉人設對話寫入今日共享主串之橋接器
    │   ├── service.py          # 規則 CRUD、跨午夜免打擾、情境守衛檢查、錯誤診斷、worker 角色 LLM 生成寫入 notifications 並發佈 ProactiveMessageEvent
    │   ├── scheduler.py        # 將啟用中的 proactive_rules 同步註冊至 APScheduler
    │   └── router.py           # /api/v1/proactive/*
    ├── memory_consolidation/   # (Phase 2.5 — M13B-1/2 / M13D.1) L4 夜間做夢覆盤、一鍵去重清理、實體 CRUD 與 Markdown 記憶匯出
    │   ├── schemas.py          # 整理狀態、簡報、人物、策略與實體 CRUD 模型
    │   ├── signals.py          # interaction_signals 寫入與批次讀取輔助
    │   ├── digest.py           # 每日自動日誌（auto_digest）彙整生成
    │   ├── prompts.py          # 做夢覆盤 Prompt 模板
    │   ├── overview.py         # 總覽查詢聚合（brief / people / policies / pending stats）
    │   ├── store.py            # 記憶產物持久化與 user_explicit 保護寫入邏輯
    │   ├── dreamer.py          # L4 做夢核心：CONSOLIDATION_LOCK、4h 冷卻、快慢雙通道、事實/人物/簡報/相處策略更新
    │   ├── scheduler.py        # 每日當地 03:30 排程 ＋ Docker 啟動補跑檢查
    │   ├── crud.py             # 人物檔案與相處策略 CRUD（含一鍵去重清理）
    │   ├── exporter.py         # Markdown 記憶備份包匯出
    │   └── router.py           # /api/v1/memory/consolidation/*
    ├── channels/               # (Phase 2A / M13A / M13B-1 / M13C.2 / M14A) 外部隨身通訊通道
    │   └── discord/
    │       ├── schemas.py      # Discord 設定、執行狀態與測試推播 Pydantic 模型
    │       ├── config.py       # 讀寫加密 Bot Token、Allowlist User ID、推播/對話頻道與啟用開關
    │       ├── views.py        # Embed 建構器與 HITL 互動按鈕（警告前置鎖定），延遲匯入 discord
    │       ├── commands.py     # 6 顆零 Token Slash Commands (/help, /summary, /habit, /today, /pomo, /new) 與白名單守衛
    │       ├── message_handler.py # 共用每日主對話、#notify 靜默過濾、#chat 分段氣泡發送、記帳草稿卡導流至 #notify、氣泡訊息映射快取；M14A 支援讀取圖片／PDF 附件與純傳圖免打字（M14B 移除重複發佈的第 2 次 UserRepliedEvent）
    │       ├── notify_dispatch.py # (M13C.2) #notify 單行純通知派送與 Emoji 核銷連動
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
    │   ├── loop.py             # 受控對話迴圈（M14B 重排流水線：附件落盤與視覺橋接提前至 Gate 1 前；可選自動語意召回、昨日前情提要、單輪多草稿、分段氣泡切分與防時間戳回音剝離）
    │   ├── sync_runner.py      # (M14B 新增) 從 loop.py 抽出之同步執行輔助以減壓檔案長度
    │   ├── daily_rotation.py   # Web/Discord 每日共享主對話（channel="main"）、啟動/04:00 惰性封存輪替與昨日前情提要擷取
    │   ├── bubbles.py          # 分段氣泡安全切分器（保護程式碼塊/表格；M13C 補安全空行 \n\n 備援切分）與防時間戳回音正則剝離
    │   ├── history.py          # 滑動視窗載入（僅為 user 訊息加當地 [MM/DD HH:MM] 前綴；近 3 則 assistant 保留 ||| 格式防退化、孤兒 tool 修剪；M14B 對附有 message_attachments 之 user 訊息附加單行標記）
    │   ├── conversations.py    # 歷史會話封存/隱藏、改名與刪除（100% 保護 L1 記憶、同步清理向量索引並連動清理硬碟附件原檔）
    │   ├── context_blocks.py   # System Prompt 動態上下文區塊組裝輔助
    │   ├── attachments.py      # (M14A) 附件核心管理
    │   ├── attachment_media.py # (M14A/M14B 拆分) Pillow EXIF 轉正縮圖、pypdf 抽字與掃描頁圖處理
    │   ├── attachment_governance.py # (M14A/M14B 拆分) 30 天到期原檔清理、孤兒暫存清理與釘選保護邏輯
    │   ├── vision_bridge.py    # (M14A) 方案 C 黃金混合視覺橋接、大 PDF 分批閱讀合併與 file_category 分類標記
    │   ├── attachment_tools.py # (M14A) Agent 工具：pin_attachment（標記重要不可刪／分類修正）與 list_attachments（M14B 預設過濾 message_id IS NOT NULL）
    │   ├── attachment_router.py # (M14A) /api/v1/agent/attachments 上傳、預覽、釘選／分類更新與清理端點
    │   ├── tool_definitions.py # 工具 Schema 定義（含安全遺忘、記帳與修改交易、附件釘選／查詢、通知核銷、排程全控、日記、週習慣、L1 刪除）
    │   ├── finance_schemas.py  # (M14B 新增) 從 tool_definitions.py 抽出之財務工具 Schema
    │   ├── tool_selector.py    # (M14B 新增) 9 大工具域動態篩選器（整合 Gate 1 結果、5 項硬鎖與 feature_* 模組開關）
    │   ├── tools.py            # 工具執行派發註冊表（含 feature_habits_enabled 與 feature_diary_enabled 雙重攔截）
    │   ├── finance_tools.py    # 記帳提案工具實作（propose_transaction，及 M13C.2 list_recent_transactions / update_transaction）
    │   ├── notification_tools.py # acknowledge_notification 工具（於 #chat 自然提及已完成時核銷待處理通知）
    │   ├── schedule_tools.py   # list_schedules、update_schedule、complete_schedule、delete_schedule、get_pomodoro_status
    │   ├── profile_tools.py    # L1 長期用戶偏好寫入（save_user_preference，永遠常駐）與精準刪除（delete_user_preference）
    │   ├── habit_tools.py      # list_habits、create_habit（含 frequency_type, target_per_week, end_date）與 log_habit
    │   ├── diary_tools.py      # write_diary 與 search_diary 工具實作（依 feature_diary_enabled 生效）
    │   ├── forget_tools.py     # (M13B-2 / M14B Gate 2) plan_forget_memory 與 execute_forget_plan 兩階段安全遺忘工具（含同輪禁偷跑與 Decision >= 0.90 確認鎖）
    │   ├── persona.py          # Markdown 人設 CRUD、分段氣泡語氣規則、即時番茄鐘與待處理通知摘要注入，並精簡注入 memory_brief、relationship_policies 與 people_entities 摘要
    │   ├── memory.py           # L1 用戶畫像 CRUD（含 PATCH/DELETE、僅載入 status='active'）+ 統一搜尋入口（呼叫 hybrid_search）
    │   ├── tombstones.py       # (M13B-2 / M13D.1) 不可逆 SHA-256 防寫回墓碑建立與比對邏輯（覆蓋做夢、向量重建與混合檢索）
    │   ├── forget_service.py   # (M13B-2 已落地) 兩階段安全遺忘管線（鎖定 CONSOLIDATION_LOCK、依 ID 清理、寫墓碑與刷新檢索驗證）
    │   ├── semantic_schemas.py # (M11B) 語意記憶設定與狀態模型
    │   ├── semantic_config.py  # (M11B / M13D) 語意記憶設定讀寫、遮罩防覆寫與引擎狀態偵測（sqlite-vec vs python-cosine）；透過 roles.py 統一解析 Embedding 連線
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
        ├── providers.py        # 命名 LLM 供應商連線池 CRUD、切換啟用中供應商與 LiteLLM YAML 匯入
        ├── role_router.py      # (M13D) /api/v1/settings/model-roles 讀寫與單角色連線測試端點
        ├── service.py          # 系統設定讀寫（LLM 設定、功能模組開關含 feature_diary_enabled 與 chat_bubble_split_enabled、時區、Firefly 連線測試）
        └── router.py           # /api/v1/settings/*
```

### 2.2 雙軌 LLM 抽象層、統一供應商連線池與五角色模型路由（`llm/` + `settings/providers.py` + `role_router.py`）

為兼顧「開源新手開箱即用」、「本機模型（Ollama / LiteLLM Proxy）零摩擦接入」與「進階玩家多模型與背景成本控制」，所有上層邏輯一律只呼叫 `LLMClient`（對話）或 `EmbeddingClient`（向量）：

```python
class LLMClient(Protocol):
    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        response_format: dict | None = None,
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
- **表單即時探測（Inline Probe）**：`POST /api/v1/settings/test-llm`、`POST /api/v1/settings/providers/fetch-models`、`POST /api/v1/agent/memory/semantic/test` 與 **`POST /api/v1/settings/model-roles/{role}/test`** 皆接受請求 body 直接傳入當下表單值（傳入遮罩值或省略才回退讀取 SQLite）。
- **統一供應商連線池（`llm_providers`）**：管理一組或多組供應商的 `name`、`provider_mode`、`base_url`、`api_key_encrypted`、`cached_models_json`。一般用戶僅需建立 **1 組供應商**（OpenAI / Gemini / Ollama / LiteLLM Proxy）；需要跨廠商混搭（如 DeepSeek 聊天 ＋ 本機 Ollama Embedding）時可選擇性新增第 2 組。
- **五角色統一路由（M13D — `llm/roles.py` & `llm/factory.py`）**：
  - `ModelRole = Literal["chat", "worker", "embedding", "vision", "decision"]`
  - `chat`：主對話 Agent（必填；跟隨當前啟用中之 `llm_providers` 與 `default_model`，亦可直接在角色表切換）。
  - `worker`：背景輕量任務（主動陪伴、護眼橋接、日記批註、月報、L4 夜間做夢；留空時平滑跟隨 `chat`）。
  - `embedding`：L2 語意向量記憶（呼叫 `POST {base_url}/embeddings`，純用 `httpx.AsyncClient` 零 PyTorch 依賴；由 `semantic_config.py` 透過 `roles.py` 統一解析）。
  - `vision`：圖片與 PDF 多模態閱讀（M14A 已正式啟用；留空時平滑跟隨 `chat`）。
  - `decision`：前置決策閘門（M14B 已正式啟用，硬逾時 `4.0s`；走標準 OpenAI 相容介面，使用者可透過自家 LiteLLM Proxy 轉接 Gemini/Nvidia/本機決策備援，或一般大眾指定輕量快模型；留空時代表未啟用）。
- **向後相容與零痛遷移**：讀取 `role_worker_*` 與 `role_embedding_*` 時，若新鍵尚未設定，自動平滑回退讀取舊鍵（`worker_provider_id`、`embedding_provider_id`、`embedding_model`）；更新新鍵時同步維持舊鍵相容，確保既有測試與升級用戶零斷線。

### 2.3 Firefly III 雙軌保護、多幣別、標籤、兩階段確認與已入帳修改（`finance/`）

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
  - **已入帳交易安全修改（M13C.2 `BUG-020`）**：新增 `GET/PUT` 合併更新與 `PATCH /api/v1/finance/transactions/{tx_id}`，搭配 Agent `list_recent_transactions` 與 `update_transaction` 工具，可安全回頭修改已入帳交易的標籤（`tags`）、分類、品項或金額而不清空其餘欄位。
  - 支援單輪多筆草稿與 `conversation_id` 隔離；上游 Firefly `422` 與 `503` 明確分流；Firefly 離線時絕不阻斷主服務或月報生成。

### 2.4 Agent 短期記憶滑動視窗、每日共享主對話、分段氣泡、五層記憶與安全遺忘

- **短期記憶防回音鐵律（M11.1 / M13A / M13A.1 / M14B）**：`agent/history.py` 以 `ORDER BY id DESC LIMIT 40` 取得最新訊息反轉正序並修剪孤兒 `tool`；**僅對 `role == "user"` 訊息加上當地 `[MM/DD HH:MM]` 前綴**（禁止加在 `assistant` 訊息上），且於輸出端再執行一次防禦性正則剝離（`strip_echoed_timestamps`）；M14B 起對附有 `message_attachments` 之 `user` 訊息自動附加單行標記（含 `#id`、檔名、分類與摘錄前段）以打通跨輪追問。
- **Web & Discord 每日共享主對話與跨日無縫延續（M13A）**：
  - 採**當地時區 04:00 換日線**定義「邏輯日」（`logical_date = (local_dt - 4h).date()`），並附 **2 小時靜置保護**（避免熬夜聊到 04:05 被腰斬）。
  - **雙觸發自動封存**：① Docker / 後端啟動時（`lifespan.py`）自動將屬於「前一個邏輯日且距最後發言 $\ge 2$ 小時」的未封存主對話標記 `is_archived = 1`（不預建空串）；② 收到新訊息時（`daily_rotation.py`）惰性檢查是否跨日封存並建立今日共享主串（`channel = "main"`，標題 `YYYY-MM-DD 對話`）。
  - **昨日脈絡延續**：當今日新主對話累積訊息數 $< 6$ 筆時，自動從近 48 小時內最近一筆已封存主對話擷取最後最多 6 則非 tool 對話（附當地時間戳、限總長 $\le 900$ 字）作為唯讀 `## Previous Day Context` 注入 System Prompt，零額外摘要費用且隔天醒來無縫接軌。
- **活人分段氣泡（M13A / M13C 修復 `BUG-013`）**：由 `app_settings["chat_bubble_split_enabled"]`（預設 `"true"`）控制。開啟時 System Prompt 引導 Agent 在日常聊天使用 `|||` 分成 2–4 則自然短氣泡；`bubbles.py` 補上**程式碼塊／清單／表格安全的 `\n\n` 空行段落備援切分**，同時在 `history.py` 對**近 3 則歷史 `assistant` 訊息保留 `|||` 格式**（更早期才轉為換行）避免上下文風格退化。資料庫仍以**單一 `messages` 紀錄**保存，不消耗 40 筆滑動記憶視窗。
- **五層記憶動態注入 ＋ L2 語意混合檢索 ＋ 安全遺忘（M11B + M13B-1/2 + M13D.1）**：
  - 提供 `save_user_preference` 與 `delete_user_preference` 工具，及前端「L1 畫像」面板行內編輯與刪除；支援 FTS5 + 向量 RRF（$k = 60$）混合召回與可開關自動語意召回 Top-3。
  - System Prompt 精簡注入五層記憶結構：① 活躍 L1 `user_profile_facts`（僅載入 `status='active'`）；② 最新 `memory_brief`（近 14 天生活脈絡簡報，$\le 600$ 字）；③ 活躍 `relationship_policies`（「該怎麼對待你」最多 8 條原則）；④ 近期相關 `people_entities`（精簡人物關係摘要，上限 10 筆）。
  - 兩階段安全遺忘管線（`agent/forget_service.py` + `agent/tombstones.py`）先唯讀盤點、經明確確認後鎖定 `CONSOLIDATION_LOCK` 僅依 ID 清理、寫入不可逆 SHA-256 墓碑防寫回（覆蓋做夢、向量重建與混合檢索）並驗證 FTS5/向量索引已刷新。

### 2.5 九大工具域切分表（M14B `agent/tool_selector.py`）

全系統 27 顆工具依職責劃分為 **9 大工具域**（支援多選陣列 `list[ToolDomain]`，並強制先套用 `feature_diary_enabled` / `feature_habits_enabled` 模組開關之 Schema ＋ Dispatcher 雙重過濾）：

| 工具域 (`ToolDomain`) | 包含工具 | 備註 |
| :--- | :--- | :--- |
| `finance` | `get_finance_options`, `propose_transaction`, `confirm_transaction`, `cancel_transaction_draft`, `query_finance`, `list_recent_transactions`, `update_transaction` | 未命中此域時，連帶略過 `build_firefly_context_block` 外部 HTTP 請求 |
| `schedule` | `create_schedule`, `list_schedules`, `update_schedule`, `complete_schedule`, `delete_schedule`, `start_pomodoro`, `get_pomodoro_status` | 含排程與番茄鐘 |
| `habit` | `create_habit`, `list_habits`, `log_habit` | 受 `feature_habits_enabled` 控制（Schema ＋ Dispatcher 雙重過濾） |
| `attachment` | `pin_attachment`, `list_attachments` | 搭配 M14A 6 類 `file_category` 進行釘選與分類檢索 |
| `forget` | `plan_forget_memory`, `execute_forget_plan` | 搭配 Gate 2 同輪禁偷跑 ＋ Decision $\ge 0.90$ 客觀確認鎖 |
| `diary` | `write_diary`, `search_diary` | 受 `feature_diary_enabled` 控制（Schema ＋ Dispatcher 雙重過濾） |
| `profile` | `save_user_preference`, `delete_user_preference` | **`save_user_preference` 永遠常駐**（約 ~160 tokens），防閒聊漏記偏好 |
| `notification` | `acknowledge_notification` | 對話自然核銷近 6 小時通知 |
| `memory_search` | `search_memory` | 主動關鍵字／混合檢索歷史對話與日記 |

### 2.6 多模態附件分類標準（M14A，`file_category`，供 M14B Decision 檢索索引）

所有上傳至 `message_attachments` 的圖片與 PDF 一律標記單一標準化分類碼（ASCII 枚舉，M14B 決策模型可直接以 `choice` 與 SQL 索引精準檢索）：

| 分類碼 (`file_category`) | 語意範圍 | 典型應用 |
| :--- | :--- | :--- |
| `receipt_invoice` | 發票、消費收據、點餐明細、銀行／支付轉帳截圖 | 自動鎖定 `finance` 工具域觸發 `propose_transaction` 記帳草稿 |
| `schedule_poster` | 活動海報、課表、機票／車票、訂位或會議時間表 | 自動鎖定 `schedule` 工具域觸發 `create_schedule` 加入 Google 日曆 |
| `document_study` | 講義、論文、簡報、合約、說明書、電子帳單 PDF | 長篇閱讀問答、重點整理、常用釘選保護 |
| `screenshot_ui` | 軟體介面、網頁畫面、程式碼錯誤訊息截圖 | 除錯排查、設定說明 |
| `personal_photo` | 日常分享照片、旅遊風景、食物照、梗圖 | 夥伴自然互動、可選寫入日記 |
| `other` | 其他無法歸類之附件 | 預設回退分類 |

---

## 3. SQLite 單一核心資料庫設計

所有 W.A.S.A.T. 自有資料集中儲存於單一 SQLite 檔案（預設 `data/wasat.db`），啟動時強制執行：
- `PRAGMA journal_mode=WAL;`
- `PRAGMA foreign_keys=ON;`
- `PRAGMA busy_timeout=5000;`

*(註：高頻 15 秒一次的宿主機在席心跳存於記憶體 `PresenceTracker`，**不每 15 秒寫入 SQLite**；M14B 的行程裁決快取與最近 20 筆除錯追蹤亦存於記憶體環形緩衝，**零新增資料表**，避免無謂 SSD 寫入放大與遷移風險。)*

### 3.1 核心資料表（Phase 1 + Phase 2A + M13A–M14B）

| 資料表 | 用途 | 關鍵欄位 |
| :--- | :--- | :--- |
| `app_settings` | 系統與全域設定（含功能模組開關：`feature_habits_enabled`、`feature_proactive_enabled`、`feature_reviews_enabled`、`feature_diary_enabled`；主動陪伴與 Worker 設定、`proactive_desk_whitelist_keywords`；Discord 設定；Google OAuth 與雙向同步設定；M11B 語意記憶設定：`semantic_memory_enabled`、`semantic_auto_recall_enabled`、`semantic_auto_recall_top_k`、`semantic_auto_recall_min_score`、`embedding_source_mode`、`embedding_provider_id`、`embedding_model`、`embedding_custom_base_url`、`embedding_custom_api_key`（加密）、`semantic_last_indexed_at`、`semantic_last_error`；M13A `chat_bubble_split_enabled`；M13B-1 `consolidation_enabled`、`consolidation_last_run_at`、`consolidation_watermark_msg_id`、`consolidation_cooldown_hours`、`consolidation_min_new_messages`；M13C 微休息與在席設定鍵：`break_engine_enabled`、`presence_host_enabled`、`break_micro_interval_min` (預設 `20`)、`break_micro_duration_sec` (預設 `20`)、`break_long_interval_min` (預設 `60`)、`break_long_duration_sec` (預設 `300`)、`break_idle_pause_sec` (預設 `120`)、`break_idle_reset_sec` (預設 `300`)、`break_snooze_min` (預設 `5`)、`break_pause_during_fullscreen` (預設 `"false"`)、`break_pause_during_pomodoro` (預設 `"false"`)、`break_pause_during_away_schedule` (預設 `"true"`)、`break_notify_discord` (預設 `"false"`)；M13D 統一五角色模型分配鍵：`role_worker_provider_id`、`role_worker_model`、`role_embedding_provider_id`、`role_embedding_model`、`role_vision_provider_id`、`role_vision_model`、`role_decision_provider_id`、`role_decision_model`；M14A 附件保留設定：`attachment_retention_days` (預設 `"30"`)、`attachment_auto_cleanup_enabled` (預設 `"true"`)；以及 **M14B 決策閘門開關：`decision_turn_router_enabled` (預設 `"true"`)、`decision_forget_gate_enabled` (預設 `"true"`)、`decision_schedule_guard_enabled` (預設 `"true"`)**，三者均僅在 `decision` 角色已設定時生效） | `key` (PK), `value` (TEXT), `is_secret` (BOOL, 加密存放), `updated_at` |
| `llm_providers` | 命名 LLM 供應商連線池設定檔 | `id` (PK), `name` (UNIQUE), `provider_mode`, `base_url`, `api_key_encrypted`, `default_model`, `cached_models_json`, `is_active`, `created_at`, `updated_at` |
| `personas` | 人設 Markdown（支援完整 CRUD） | `id` (PK), `name`, `content_md`, `is_active`, `updated_at` |
| `conversations` | 對話執行緒（`channel="main"` 代表 Web/Discord 共享之每日主對話；保留 `web`/`discord`/`cubic` 舊資料相容） | `id` (PK), `title`, `channel` (`main`/`web`/`discord`/`cubic`), `is_archived` (INT DEFAULT 0), `created_at`, `updated_at` |
| `messages` | 對話訊息與工具紀錄（每輪回覆維持 1 筆，不受分段氣泡膨脹影響） | `id` (PK), `conversation_id` (FK), `role`, `content`, `tool_calls_json`, `created_at` |
| `messages_fts` | **FTS5 全文檢索虛擬表** | 以 Trigger 與 `messages.content` 同步（`trigram` tokenizer；1–2 字 CJK 自動降級 `LIKE`） |
| `message_attachments` *(M14A)* | 圖片與 PDF 附件中繼資料、文字摘錄、6 類分類與 30 天保留治理（**絕不存檔案二進位**） | `id` (PK), `conversation_id` (FK NULL), `message_id` (FK NULL), `filename` (TEXT), `mime_type` (TEXT), `kind` (`'image'\|'pdf'`), `file_category` (TEXT DEFAULT `'other'`), `file_size` (INT), `storage_path` (TEXT), `batch_group_id` (TEXT NULL), `chunk_index` (INT NULL), `chunk_total` (INT NULL), `page_range` (TEXT NULL), `extracted_text` (TEXT NULL), `is_pinned` (INT DEFAULT 0), `pin_reason` (TEXT NULL), `expires_at` (TEXT NOT NULL), `file_deleted_at` (TEXT NULL), `created_at` (TEXT NOT NULL)<br>索引：`idx_attachments_conv_msg(conversation_id, message_id)`、`idx_attachments_cat_pin_exp(file_category, is_pinned, expires_at)`、`idx_attachments_batch(batch_group_id)` |
| `user_profile_facts` | **第 1 層記憶：核心事實、偏好、承諾與界限** | `id` (PK), `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id` (NULLABLE), `updated_at`, `fact_type` (`fact`\|`preference`\|`commitment`\|`boundary`, DEFAULT `'fact'`), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'user_explicit'`), `confidence` (REAL DEFAULT 1.0), `status` (`active`\|`superseded`\|`expired`, DEFAULT `'active'`), `evidence_quote` (TEXT NULL), `expires_at` (TEXT NULL) |
| `diary_entries` | **第 2 層記憶：每日筆記、自動日誌與獨立頁邊批註** | `id` (PK), `entry_date`, `title`, `mood`, `content`, `tags_json`, `source` (`web`\|`discord`\|`agent`\|`auto_digest`), `created_at`, `updated_at`, `agent_feedback` (TEXT NULL), `feedback_updated_at` (TEXT NULL) |
| `diary_fts` | 日記 FTS5 全文檢索虛擬表 | 以 Trigger 與 `diary_entries(title, content)` 同步（1–2 字 CJK 自動降級 `LIKE`） |
| `memory_briefs` | **第 3 層記憶：近期處境與生活脈絡簡報** | `id` (PK), `brief_md` (TEXT), `watermark_message_id` (INT), `signals_processed` (INT DEFAULT 0), `created_at` (TEXT) |
| `people_entities` | **第 4 層記憶：人物與關係檔案** | `id` (PK), `name` (TEXT UNIQUE), `aliases_json` (TEXT DEFAULT `'[]'`), `relationship` (TEXT DEFAULT `''`), `summary` (TEXT DEFAULT `''`), `notes` (TEXT DEFAULT `''`), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'auto_inferred'`), `updated_at` (TEXT) |
| `relationship_policies` | **第 5 層記憶：做夢產物「該怎麼對待你」相處策略** | `id` (PK), `policy_key` (TEXT UNIQUE), `category` (`banter`\|`warmth`\|`style`\|`boundary`), `instruction` (TEXT), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'auto_inferred'`), `confidence` (REAL DEFAULT 0.7), `active` (INT DEFAULT 1), `updated_at` (TEXT) |
| `interaction_signals` | **隱式反饋與交互元資料** | `id` (PK), `signal_type` (`discord_reaction`\|`reply_latency`\|`notification_ack`), `message_id` (INT NULL), `discord_message_id` (TEXT NULL), `signal_value` (TEXT), `context_snippet` (TEXT DEFAULT `''`), `processed` (INT DEFAULT 0), `created_at` (TEXT) + `idx_signals_processed_created(processed, created_at)` |
| `forgotten_tombstones` / `forget_plans` | **不可逆雜湊防寫回墓碑與兩階段遺忘計畫（M13B-2 / M13D.1）** | 儲存不可逆 SHA-256 雜湊與兩階段唯讀盤點暫存計畫（零明文原文，定義於 `core/schema_ddl_memory.py`） |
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
| **LLM Providers** | `GET/POST /settings/providers` · `PUT/DELETE /settings/providers/{id}` · `POST /settings/providers/{id}/activate`<br>`POST /settings/providers/fetch-models` · `POST /settings/providers/import-litellm-yaml` | 命名供應商連線池 CRUD、切換啟用、`/v1/models` 探測與 LiteLLM YAML 安全匯入 |
| **Model Roles (M13D)** | `GET /settings/model-roles`<br>`PUT /settings/model-roles`<br>`POST /settings/model-roles/{role}/test` | 讀取五角色目前分配與生效摘要、批次更新五角色分配（同步向後相容舊鍵）、針對單一角色（`chat`/`worker`/`embedding`/`vision`/`decision`）即時測試連線（支援未儲存表單覆寫） |
| **Decision *(M14B 新增)*** | `GET /decision/config`<br>`PUT /decision/config`<br>`GET /decision/recent` | 讀取／更新三個決策閘門獨立開關（`turn_router_enabled` / `forget_gate_enabled` / `schedule_guard_enabled`）與角色就緒狀態（`role_configured`、`effective_model`）；查詢最近 20 筆記憶體決策追蹤紀錄（`gate`, `latency_ms`, `outcome`, `fallback`, `timestamp` — 脫敏不存敏感對話全文） |
| **Attachments *(M14A)*** | `POST /agent/attachments`<br>`GET /agent/attachments`<br>`GET /agent/attachments/{id}/file`<br>`PATCH /agent/attachments/{id}`<br>`DELETE /agent/attachments/{id}`<br>`POST /agent/attachments/cleanup` | Multipart 上傳圖片／PDF（支援 `batch_group_id` / `chunk_index` / `chunk_total` / `page_range`）；依分類／釘選／會話查詢附件清單；回傳原檔預覽（若實體檔已逾 30 天清除則回傳 `410 Gone`）；更新 `is_pinned` / `pin_reason` / `file_category`；刪除單筆附件；立即執行已到期未釘選原檔清理 |
| **Notifications** | `GET /notifications?status=all\|pending\|done\|dismissed\|expired&limit=30`<br>`POST /notifications/{id}/ack`<br>`GET /notifications/stats?days=30` | 查詢獨立通知清單與未處理數、單筆標記 `done`（做了）或 `dismissed`（沒做）並同步清除 Cubic/Toast、以及 30 天通知履約率統計 |
| **Presence & Breaks (M13C)** | `POST /presence/heartbeat`<br>`GET /presence/status`（含 `host_connected` 與牆鐘即時累計/倒數）· `PUT /presence/config`<br>`POST /presence/break/action`（`done` \| `snooze` \| `skip`）<br>`POST /presence/break/trigger`（開發／手動試跑測試） | 接收宿主機／瀏覽器雙軌獨立槽位在席心跳（60s 內 `host_agent` 嚴格優先）、查詢在席與連續久坐倒數、讀寫微休息與健康優先暫停開關，以及完成／延後／略過當次休息 |
| **Finance** | `GET /finance/options` · `GET /finance/summary?range=today\|month&currency=`<br>`POST /finance/transactions` · `GET /finance/transactions/recent?limit=10` · `PATCH /finance/transactions/{tx_id}` · `DELETE /finance/transactions/{tx_id}` | 帳戶/幣別/分類/標籤選項、依幣別摘要、手動記帳、近期交易查詢、已入帳交易合併修改（M13C.2）與一鍵刪帳 |
| **Finance Drafts** | `GET /finance/drafts?status=pending&conversation_id=` · `POST /finance/drafts`<br>`POST /finance/drafts/{id}/confirm` · `POST /finance/drafts/{id}/cancel` | 指定會話待確認草稿（自動過濾封存/過期草稿）、建立草稿（含幣別繼承、後綴正規化與 `tags`）、確認覆寫寫入 Firefly 或取消 |
| **Agent** | `POST /agent/chat`（回應附 `bubbles: list[str]`；M14A 擴充 `attachment_ids: list[int] = []`）<br>`GET /agent/conversations/daily` · `POST /agent/conversations/daily/rotate`<br>`GET /agent/conversations?include_archived=false` · `GET/PATCH/DELETE /agent/conversations/{id}`<br>`GET/POST /agent/personas` · `PUT/DELETE /agent/personas/{id}`<br>`GET /agent/memory/profile` · `PATCH/DELETE /agent/memory/profile/{id}`<br>`GET /agent/memory/search?q=&limit=10` | SSE 對話串流（支援只傳附件不打字；單輪最多 4 個獨立附件，或單一前端拆分大 PDF 最多 10 個同 `batch_group_id` 上傳分片；含 M14B Gate 1 前置多域分流與讀空氣、分段氣泡、單輪多草稿、滑動視窗、可選自動語意召回、昨日前情提要、五層記憶注入）、每日共享主會話輪替、人設 CRUD、L1 畫像管理與 Hybrid 混合檢索 |
| **Semantic Memory** | `GET /agent/memory/semantic/status` · `PUT /agent/memory/semantic/config`<br>`POST /agent/memory/semantic/test` · `POST /agent/memory/semantic/reindex` · `DELETE /agent/memory/semantic/index` | 語意記憶狀態與引擎偵測、設定、探測維度、重建與清空索引 |
| **Memory Consolidation & Forget (M13B-1/2)** | `GET /memory/consolidation/status` · `POST /memory/consolidation/run`（支援 `force=true`）<br>`GET /memory/consolidation/overview`<br>`/memory/consolidation/{people,policies,export}`<br>`/memory/consolidation/forget/{plan,execute}` · `GET /memory/consolidation/tombstones` | L4 做夢覆盤狀態／觸發／總覽、人物檔案與相處策略 CRUD（含一鍵去重清理）、Markdown 記憶匯出，以及兩階段安全遺忘與不可逆墓碑查詢 |
| **Scheduler** | `GET/POST/PATCH/DELETE /scheduler/items`<br>`GET /timeline?view=day\|week\|month&date=YYYY-MM-DD`<br>`POST /scheduler/pomodoro/start\|pause\|resume\|stop` · `GET /scheduler/pomodoro/current` | 排程/待辦/提醒 CRUD（附 `synced_providers`，支援 `emit_event`）、時間線聚合與 UTC 牆鐘番茄鐘控制 |
| **Habits** | `GET/POST /habits` · `PATCH/DELETE /habits/{id}`<br>`POST /habits/{id}/log` · `DELETE /habits/logs/{log_id}` · `GET /habits/heatmap?days=365&habit_id=` | 每日與每週彈性習慣 CRUD、打卡/撤銷、Streak 與 365 天熱力圖 |
| **Diary** | `GET /diary?month=YYYY-MM&q=&mood=` · `POST /diary` · `GET/PATCH/DELETE /diary/{id}`<br>`POST /diary/{id}/feedback` | 日記月份列表、關鍵字/心情篩選、完整 CRUD 與獨立人設頁邊批註（不改動原文） |
| **Reports** | `GET /reports/monthly` · `GET /reports/monthly/{month}` · `POST /reports/monthly/{month}/generate` | 歷史月報清單、查詢指定月份報表與即時重算（M14A 附帶附件分類統計與待清理詢問清單） |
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

#### B. 伺服器狀態推播（Server → Client，五態完整契約）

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

## 5. 前端架構設計（`frontend/`，維持極簡低耦合預留 M15 介面重塑）

前端採用 **Vite ＋ React 18+ ＋ TypeScript（嚴格模式）＋ Tailwind CSS ＋ Recharts ＋ Zustand ＋ lucide-react**，打包為純靜態 SPA。**頂部導覽列維持精簡 5 格**（`Dashboard` / `Agent` / `Timeline` / `Habits` / `Settings`），右側為「🔔 通知中心」圖示按鈕與下拉抽屜；所有彈出抽屜（`NotificationDrawer`）與編輯彈窗（`MemoryEditModal`）一律使用 React **`createPortal(..., document.body)`** 渲染，徹底避免受到父層 `backdrop-blur` 或 `overflow` 剪裁破版。

### 5.1 目錄結構（含 M13D / M14A / M14B 設定頁與附件元件）

```text
frontend/src/
├── main.tsx
├── App.tsx                         # 路由、全域版面、頂層 /ws/cubic 持久連線、環境模式同步與主動陪伴浮動 Toast
├── api/
│   ├── client.ts                   # 統一 fetch / 錯誤攔截 / BaseURL 封裝
│   ├── finance.ts                  # 記帳、帳戶/幣別/分類/標籤選項、近期交易修改/刪除與會話隔離草稿 API
│   ├── agent.ts                    # 對話 SSE 串流、每日共享主對話輪替、會話管理、人設 CRUD、L1 記憶與 Hybrid 檢索 API
│   ├── attachments.ts              # (M14A) /api/v1/agent/attachments/* 封裝與檔案預覽 URL
│   ├── decision.ts                 # (M14B 新增) /api/v1/decision/{config,recent} 封裝
│   ├── notifications.ts            # /api/v1/notifications/* 通知清單、核銷與履約統計 API
│   ├── presence.ts                 # (M13C) /api/v1/presence/* 封裝（含瀏覽器備援心跳）
│   ├── modelRoles.ts               # (M13D) /api/v1/settings/model-roles/* 封裝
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
├── utils/
│   └── pdfSplitter.ts              # (M14A) 使用輕量 pdf-lib 於瀏覽器端拆解大型 PDF（>15MB 或 >20頁）為每批 10 頁安全分片（上限 10 批）
├── stores/
│   ├── useCubicStore.ts            # 虛擬終端即時狀態（五態）、全域連線狀態、TTL 倒數與 dismissedNotifyTimestamp 去重
│   └── useAppStore.ts              # 系統設定狀態、主題、appEnv (DEV/PROD) 與功能模組開關狀態
├── components/
│   ├── layout/                     # Navbar (含 🔔 通知中心紅點), NotificationDrawer (createPortal), StatusBadges, ProactiveToast
│   ├── finance/                    # QuickExpenseForm, TagSelector, CategoryDonutCard, RecentTransactionsCard
│   ├── agent/
│   │   ├── AttachmentTray.tsx      # (M14A) 獨立極簡附件預覽條（縮圖／PDF 批次進度／移除鈕／📎 選檔）
│   │   ├── ChatMessageBubble.tsx   # 支援 ||| 分段氣泡；顯示訊息附帶之縮圖或 PDF 膠囊、分類徽章與一鍵 📌 釘選保護鈕
│   │   └── ...                     # AgentChatArea, AgentDiarySection, ConversationSidebar, AgentChatInput, DraftConfirmCard, AgentMemoryPanel, ProfileFactCard, PersonaEditorModal
│   ├── memory/                     # MemoryEditModal (createPortal 多行編輯視窗), MemoryEntitiesSection, MemoryPeopleList 等記憶與做夢中心元件
│   ├── diary/                      # DiarySidebar, DiaryWorkspace (顯示「自動日誌」徽章與獨立「💬 夥伴批註反饋」框及「✨ 請夥伴看看」鈕)
│   ├── timeline/                   # TimelineCharts, TimelineTodoList (過濾 todo/reminder + Google 同步徽章)
│   ├── reports/                    # MonthlyReportView, ReportMetricsCards
│   ├── habits/                     # HabitHeatmap, HabitCard, HabitFormModal
│   ├── settings/
│   │   ├── DismissibleNoticeBanner.tsx
│   │   ├── LlmProviderPanel.tsx        # 供應商連線池（管理 Base URL、API Key 與完整 /v1/models 探測清單）
│   │   ├── ModelRoleAssignmentCard.tsx # 五角色模型路由分配表（M14B 微調更新 Vision / Decision 說明，移除「預備」字樣）
│   │   ├── DecisionGatePanel.tsx       # (M14B 新增，極簡 <= 180 行) 三閘門獨立開關 ＋ 折疊式最近 20 筆決策分流紀錄（含延遲 ms 與 Fail-Open 狀態）
│   │   ├── ProactiveCompanionPanel.tsx # (M13D 瘦身) 移除重複的 Worker 供應商選單，改顯精簡唯讀「目前背景模型」標籤與跳轉錨點
│   │   ├── SemanticMemoryPanel.tsx     # (M13D 瘦身) 移除重複的「共用供應商／自訂外部 API」整塊大表單，只保留語意開關、自動召回與索引操作＋唯讀「目前 Embedding 模型」標籤
│   │   ├── FeatureModulesPanel.tsx
│   │   ├── BreakPresencePanel.tsx      # 20-20-20 微休息設定、健康優先暫停開關與隱私警示
│   │   ├── DiscordChannelPanel.tsx
│   │   ├── GoogleSyncPanel.tsx / GoogleSyncConfigFields.tsx / GoogleSyncActions.tsx
│   │   └── CubicSimulatorCard.tsx
│   └── virtual-cubic/              # 68x46mm (aspect-[68/46]) 虛擬 HoloCubic 模擬器
│       ├── VirtualCubicFrame.tsx   # 外框 + 5 顆模擬實體鍵 (L/R/U/D/HOME)
│       ├── IdleView.tsx            # 待機時鐘（含本地即時同步）與下一行程
│       ├── FinancePopupView.tsx    # 今日花費、剩餘預算、4 分類圓餅圖
│       ├── PomodoroView.tsx        # 任務與即時倒數進度條
│       ├── AgentNotifyView.tsx     # 提醒與對話氣泡
│       └── BreakCompanionView.tsx  # 68x46mm 角色喝水/眺望/伸展動態陪做畫面 ＋ 倒數進度條 ＋ 完成/延後/略過快捷提示
└── pages/
    ├── DashboardPage.tsx           # 總覽：多幣別切換 + 快速記帳 + 近期交易 + Firefly 連結 + VirtualCubic
    ├── AgentPage.tsx               # 左側支援「💬 對話 / 📓 日記」切換、預設載入每日共享主對話、聊天室與記憶面板；掛載 AttachmentTray，支援拖曳與 Ctrl+V 貼圖，送出時附帶 attachment_ids
    ├── TimelinePage.tsx            # 支援「📅 時間線與番茄鐘 / 📊 月度總結報表」子分頁切換
    ├── HabitsPage.tsx              # 每日與每週彈性習慣分組統計、打卡卡片與 52 週 GitHub 熱力圖
    └── SettingsPage.tsx            # (維持 <= 300 行) 功能模組開關、LLM 供應商連線池、五角色模型路由分配、Decision 閘門、語意向量記憶、主動陪伴、在席與微休息、記憶做夢中心、Discord Bot、Google 雙向同步、Firefly 與終端測試
```

> **M15 前置原則**：PDF 拆檔邏輯與 API 呼叫完全抽離至 `utils/pdfSplitter.ts` 與 `api/attachments.ts`，`DecisionGatePanel.tsx` 亦保持極簡獨立不膨脹 `SettingsPage.tsx`（維持 `<= 300` 行），確保 M15 前端視覺大改版零負擔、核心邏輯零返工。

### 5.2 多語系（i18n）輕量策略（防 Token 浪費原則）

- **不自製 `scan_i18n.py` 掃描腳本**。
- **前後端職責分離**：後端 API 欄位與錯誤碼維持英文、使用者資料支援 UTF-8；前端待介面重塑定型後於 M16 導入 `react-i18next`（邁向 `v1.0.0`）。

---

## 6. 基礎設施與部署架構（`infra/`）

### 6.1 兩種 Compose 檔案的明確分工與輕重選配套件支援

1. **`infra/docker-compose.dev.yml`（開發期專用）**：
   - 僅啟動隔離的 `wasat-firefly-dev`（對映本機 Port **`18080`**）與獨立資料庫 `wasat-firefly-dev-db`（Volume: `wasat_dev_firefly_db`）。
   - **完全不碰宿主機原本運行的 `firefly-iii` 容器與資料卷**。
   - 後端直接於 Conda 環境啟動熱重載：`conda activate wasat` → `uvicorn app.main:app --app-dir backend --reload --port 8000`；前端使用 `pnpm dev`。
2. **`infra/docker-compose.yml`（正式自用與開源發佈，v0.9.0+）**：
   - **輕重分離（方案 A）**：核心 `requirements.txt` 維持輕量開箱即用（含 `discord.py`、`httpx`、純 Python 餘弦向量檢索備援，以及 M14A 新增之 `Pillow`、`pypdf`、`python-multipart`）；進階選配（`litellm`、`sqlite-vec>=0.1.6`）隔離於 `requirements-optional.txt` 並由 `INSTALL_OPTIONAL: ${INSTALL_OPTIONAL:-false}` 控制（預設維持輕量；需要時於 `.env` 設 `INSTALL_OPTIONAL=true` 後重建即可）。
   - 預設啟動 `wasat-backend`（僅對容器內網 `expose: ["8000"]`，不佔用宿主機 Port `8000`；掛載 `../data:/app/data`（同時承接 `data/attachments/YYYY-MM/`）與 `../.env:/app/.env:ro`）與 `wasat-frontend`（Port `3000` / Nginx 反向代理 `/api` 與 `/ws` 至後端）。
   - **`infra/nginx.conf`**：於 `server` 區塊設定 **`client_max_body_size 20M;`**（避免正式版 Docker 上傳超過 1 MB 手機照片或 PDF 分片時噴 HTTP 413）、`/api/` 關閉緩衝支援 SSE、`/ws/` 支援 WebSocket Upgrade。
   - 透過 `extra_hosts: ["host.docker.internal:host-gateway"]` 確保容器內的後端可直接連線至宿主機既有的 Firefly III、本機 Ollama 或 LiteLLM Proxy。
   - 透過 `profiles: ["with-firefly"]` 選配啟動內建 Firefly III。
3. **宿主機在席代理（M13C，選配）**：
   - 宿主機可選執行 `python tools/presence_agent.py`（或 Windows 無視窗 `pythonw tools/presence_agent.py`）連入本機 `http://127.0.0.1:3000` 回報在席與全螢幕狀態。

### 6.2 跨平台路徑、忽略清單與環境變數規範

- Python 一律使用 `pathlib.Path`，嚴禁硬編碼反斜線 `\` 或磁碟機代號（如 `C:\`）。
- **`.gitignore` 與 `.dockerignore` 錨定規則**：永久隔離 `.env`、`*.key`、`*.pem`、`mykey.py`、`data/*.db*`、`data/attachments/`，並嚴格錨定 `/USER.md`、`/DREAMS.md`、`/memory/` 防止誤忽略 `frontend/src/components/memory/` 原始碼，皆受 `backend/tests/test_repo_ignore_rules.py` 每次 `pytest` 強制把關。
- 敏感憑證僅存於 `.env`（不入 Git）或透過 `core/security.py` 加密後存於 SQLite；回傳前端一律遮罩；前端表單禁止預填遮罩值覆蓋既有密鑰。

---

## 7. Phase 2A / 2.5 / 2.6 擴充契約（M14A 已完成；v2.10 詳定 M14B）

### 7.1 Milestone 7–13B（已完成，`v0.9.0`）
- **M7–M12.1**：習慣追蹤（每日/每週與截止日）、主動陪伴、Discord Bot（6 指令、HITL 按鈕、隔離多筆草稿）、Google 雙向增量同步（防迴圈）、可選日記、月報（含 1 號 09:00 與晚開補跑）、時間感與牆鐘番茄鐘修復（`BUG-006`～`009`）。
- **M11B (`v0.7.0`)**：選配語意向量記憶（雙模式 OpenAI 相容 Embedding、雙引擎 `sqlite-vec`/Python 餘弦、Hybrid RRF、可開關自動語意召回 Top-3）。
- **M13A / M13A.1 (`v0.8.0` / `v0.8.1`)**：獨立通知中心與 30 天履約統計、Discord `#notify`/`#chat` 分流與記帳卡搬家、活人分段氣泡、Web/Discord 共享每日主對話（開機＋04:00 換日自動封存與昨日前情延續）、時間戳回音／HoloCubic 過期行程修復、帳戶 `(TWD)` 後綴正規化（`BUG-010`）與防複讀守則（`BUG-011`）。
- **M13B-1 & M13B-2 (`v0.9.0`)**：選項 B ＋ L1 規則聯動桌前提醒靜默守衛、五層記憶底座、日記自動草稿與獨立頁邊批註、Discord Emoji Reaction 隱式反饋、L4 雙通道夜間做夢覆盤（`CONSOLIDATION_LOCK`＋4 小時冷卻）、兩階段安全遺忘管線與不可逆 SHA-256 墓碑，以及前端「記憶與做夢中心」與 Markdown 匯出。

### 7.2 Milestone 13C / 13C.2 — 體感修復、在席感知、微休息引擎與已入帳交易修改（已完成，`v0.10.2`）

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
   - **健康優先獨立可選暫停開關**：`break_pause_during_fullscreen`（預設 `false`）、`break_pause_during_pomodoro`（預設 `false`）、`break_pause_during_away_schedule`（預設 `true`）。
   - 觸發時寫入 `notifications(source_type='break')`、廣播 `BreakTriggeredEvent` 驅動 HoloCubic / `VirtualCubic` 進入 **`BREAK_COMPANION`** 倒數陪做畫面；支援 `done`、`snooze` 與 `skip`。
4. **M13C.2 增量落地（`v0.10.2`）**：
   - 已入帳交易安全修改（`BUG-020`）：新增 `PATCH /api/v1/finance/transactions/{tx_id}` 與 Agent `list_recent_transactions` / `update_transaction` 工具。
   - 新增 `proactive/break_bridge.py` 將護眼微休息轉為人設對話寫入共享主串；新增 `channels/discord/notify_dispatch.py` 支援 `#notify` 單行純通知 Emoji 核銷；`proactive/context_guard.py` 唯讀整合 `presence/engine.py` 在席狀態。

### 7.3 Milestone 13D / 13D.1 — 統一 AI 供應商連線池 ＋ 五角色模型路由中心（已完成，`v0.11.1`）

- 單一 `llm_providers` 連線池管理 Base URL、API Key 與完整 `/v1/models` 探測清單（移除 `.slice(0, 8)` 人工截斷）。
- 新增五角色模型分配表（`chat` / `worker` / `embedding` / `vision` / `decision`），後端統一透過 `llm/roles.py` 與 `llm/factory.py` 提供 `get_llm_client_for_role(db, role)` 與 `resolve_role_endpoint(db, role)`（含舊鍵平滑遷移）。
- 瘦身 `SemanticMemoryPanel` 與 `ProactiveCompanionPanel` 移除重複表單；補齊 `llm/text_utils.py`、`memory_consolidation/` 一鍵去重清理、`proactive/` 錯誤診斷，以及安全遺忘墓碑全面覆蓋做夢、向量重建與混合檢索（`BUG-001`～`BUG-028` 全數清零）。

### 7.4 Milestone 14A — 多模態圖片與 PDF 閱讀（已完成，`v0.12.0`，135/135 pytest 全過）

1. **方案 C（黃金混合視覺橋接 — `agent/vision_bridge.py`）**：
   - 透過 `llm/roles.py` 同時解析 `vision` 與 `chat` 生效端點：
     * **不同模型或需多頁分批閱讀的掃描 PDF**：採兩階段「眼睛＋大腦」——先呼叫 `vision` 模型（`tools=None`，**單次送入視覺模型上限每批 2–4 張圖**）產出結構化視覺摘錄並首行標註 `[CATEGORY: <file_category>]`；解析儲存後再交由 `chat` 主模型以完整人設與工具回覆。
     * **同一多模態模型且為單次直讀圖片**：採 Fast Path 直連（遇 HTTP 400 不支援多模態＋工具時自動降級兩階段）。
2. **純輕量影像與 PDF 處理（`agent/attachments.py` / `attachment_media.py` ＋ `frontend/src/utils/pdfSplitter.ts`）**：
   - 圖片經 `Pillow` 執行 `ImageOps.exif_transpose()` 轉正、等比縮放長邊 `<= 1600px`、壓縮為品質 85 JPEG/WebP 落盤於 `data/attachments/YYYY-MM/`。
   - 文字型 PDF 由 `pypdf` 抽取純文字；掃描圖片型 PDF（抽字 `< 50` 字）擷取內嵌頁圖交由 `vision` 分批辨識。
   - 前端 `pdf-lib` 偵測大份 PDF（`> 15 MB` 或 `> 20 頁`）自動拆分為每批 `10` 頁（**前端上傳分片上限 10 批**），標記共用 `batch_group_id` 與 `page_range`。
3. **30 天原檔自動清理 ＋ 釘選保護 ＋ 月度回顧主動詢問**：
   - 預設 `expires_at = created_at + 30 days`、`is_pinned = 0`；支援對話 `pin_attachment` 或前端 `📌` 釘選保護；到期未釘選僅刪實體原檔並寫入 `file_deleted_at`，永久保留 `extracted_text`；月報結尾主動詢問是否釘選。
4. **Discord 拍發票／丟 PDF 無縫整合**：放行「僅傳圖／PDF、不打字」訊息，自動下載落盤並走同一套 `vision_bridge` ＋ Agent 管線。

### 7.5 Milestone 14B — 選配 Decision 決策閘門與全流程精簡（`v0.13.0`，本次執行）

1. **Gate 1（對話前置分流 — `agent/loop.py` ＋ `agent/tool_selector.py` ＋ `decision/service.py`）**：
   - **重排單輪流水線**：將 `user` 訊息落盤、`bind_attachments_to_message` 與 `vision_bridge.prepare_multimodal_turn` 提前至 Gate 1 之前；Gate 1 執行於 `build_auto_recall_block` 與 `build_system_prompt` 之前。
   - **單次合併決策呼叫（`4.0s` 硬逾時）**：輸入極簡近期 3 則上下文摘要、本輪使用者輸入（含若有附件之 `file_category` 與 `extracted_text[:300]`）、以及活躍狀態摘要；單次 JSON 同時回傳：
     * `tool_domains: list[ToolDomain]`（支援多選複合任務，如 `["habit", "schedule", "finance"]`）
     * `needs_memory_recall: bool`（為 `false` 時跳過 `build_auto_recall_block` 的 `/embeddings` 網路呼叫）
     * `user_mood_energy: "playful" | "neutral" | "tired_low" | "stressed"` 與精簡 `tone_hint: str`（即時注入 `build_system_prompt`，累了立刻溫柔承接）
     * `target_file_categories: list[str]`（若命中 `attachment` 域，提示主模型優先按哪些 `file_category` 查檔）
     * `confidence: float`（若 `< 0.60` 或任何異常／逾時，自動 Fail-Open 退回全量啟用工具）
   - **5 大零成本活躍狀態硬鎖（`< 1ms`）**：`final_domains = (decision_domains | hard_locked_domains) - disabled_feature_domains`：
     1. 本會話有 24h 內 `pending` 記帳草稿（純 SQL，不打 Firefly）→ 強制鎖 `finance`
     2. 資料庫有未過期 `pending` 遺忘計畫 → 強制鎖 `forget`
     3. 近 6h 有 `pending` 通知 → 強制鎖 `notification`
     4. 番茄鐘 `running/paused` → 強制鎖 `schedule`；前 1 輪剛呼叫過某工具域 → 黏著延續該域 1 輪
     5. 本輪有附件 → 鎖 `attachment`（`receipt_invoice` 加鎖 `finance`、`schedule_poster` 加鎖 `schedule`；Fast Path 未分類圖片保底加鎖 `finance + schedule`）
   - **常駐與動態省流**：`save_user_preference` 永遠常駐防漏記；若 `finance` 不在 `final_domains` 則略過 `build_firefly_context_block` 省一次 Firefly HTTP 呼叫；Dispatcher 保持全開不攔截合法模型呼叫（僅攔截已停用模組與 Gate 2）。

2. **Gate 2（安全遺忘客觀確認鎖 — `agent/forget_tools.py`）**：
   - **同輪防偷跑硬鎖**：若本輪對話前序步驟剛呼叫 `plan_forget_memory`，硬性拒絕於同一輪執行 `execute_forget_plan`。
   - **Decision 客觀裁決**：`dispatch_agent_tool` 選填傳入 `user_message`（100% 相容既有測試與 Web Modal）；若 `decision` 就緒且 `decision_forget_gate_enabled` 開啟，將 `user_message` 與不含敏感明文的 `scope_summary` 交由 Decision 判定：必須 `is_unambiguous_consent == True` 且 `confidence >= 0.90` 才放行；否則拒絕並**保留 `plan_token`** 供使用者下輪明確回覆（未設定或逾時則 Fail-Open 退回既有 `user_explicitly_confirmed`）。

3. **Gate 3（語意級桌前靜默裁決 ＋ 零阻塞行程快取 — `core/schedule_verdict_cache.py` ＋ `proactive/context_guard.py` ＋ `presence/away_guard.py`）**：
   - 嚴守靜態優先序：L1 `away_schedule_keywords`（必靜默）＞ L1 `desk_work_keywords`／系統白名單（必放行）＞ **僅對未知灰色標題**查 `core/schedule_verdict_cache`（鍵 `(schedule_id, normalized_title)`，TTL 對齊 `end_utc`）。
   - `proactive/context_guard.py` 未命中快取且 `decision_schedule_guard_enabled` 開啟時，呼叫 `decision` 裁決一次並寫入快取（整場行程最多判 1 次）。
   - `presence/away_guard.py` 僅做 $O(1)$ 同步讀取快取（絕不 import `decision/` 或 `llm/`，零阻塞 1s/5s tick）；若未命中則非阻塞發佈 `ScheduleDeskVerdictRequestedEvent`，由 `decision/` 背景訂閱者異步裁決填入快取供下次 tick 使用。

4. **順手修復 M14A 健檢發現之 5 項邊界細節**：
   - `history.py` 載入歷史時對附有 `message_attachments` 的 `user` 訊息自動附加精簡單行標記（含 `#id`、檔名、分類與摘錄前段），打通跨輪追問與釘選。
   - 刪除 `channels/discord/message_handler.py` 重複發佈的第 2 次 `UserRepliedEvent`。
   - `attachment_tools.py` 的 `list_attachments` 預設過濾 `message_id IS NOT NULL`，並於每日 04:15 清理排程一併清理逾 24 小時仍未綁定訊息之孤兒暫存上傳檔。
   - `tool_selector.py` 與 `tools.py` 補齊 `feature_habits_enabled` 與 `feature_diary_enabled` 的 Schema ＋ Dispatcher 雙層過濾。

### 7.6 後續排程（M15 / M16）
- **M15**：前端整體視覺與介面樣貌重塑（可直接於乾淨底座上打造新佈局、附件庫與面板視覺）。
- **M16**：前端 `react-i18next` 多語系語料提取與 `v1.0.0` 正式開源發佈。