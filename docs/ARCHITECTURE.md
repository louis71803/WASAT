# W.A.S.A.T. 系統架構設計書（Architecture Specification）

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **版本**：v2.11（完整無刪減整併版：保留 v2.1–v2.10 全部 Phase 1 / Phase 2A / M13A–M14B 規格、資料表欄位、REST 查詢參數、`/ws/cubic` 硬上限與前後端完整目錄樹，補齊已落地之 **M14B.1 (`v0.13.1`) System One 雙協議**、**M15A–M15B-3 (`v0.14.0`–`v0.15.2`) 溫暖陪伴系重塑／雙向提醒待辦聯動／一鍵 `.bat`**、**M15C-Iki-1~3.1 (`v0.16.0`–`v0.16.3`) `zeikar/iki` 2.5D 浮動舞台／Decision Gate 4 表情導演／夥伴發圖與 10 檔混傳**，並正式詳定 **Milestone 15D (`v0.17.0`–`v0.17.1`)「多人格記憶分層（層 A 客觀共用 ＋ 層 B 按 `persona_id` 隔離 ＋ 夥伴交接背景 ＋ L4 雙軌做夢）」** 完整架構契約）  
> **基準文件**：`docs/UI_DESIGN_SYSTEM.md`（前端頁面與元件修改必先遵循之全域視覺規範）、`docs/PROJECT_BLUEPRINT.md` (v1.3)、`docs/REFERENCE_AUDIT.md`、`docs/PHASE2A_ROADMAP.md`、`docs/M13B_PLAN.md`、`docs/M13C_PRESENCE_AND_DECISION_PLAN.md`、`docs/UNIFIED_MODEL_HUB_PROPOSAL.md`、`docs/M14A_PLAN.md`、`docs/M14B_PLAN.md`、`docs/M15_UI_REDESIGN_PLAN.md`、`docs/M15C_IKI_ARCHITECTURE_PLAN.md`、`docs/MULTI_PERSONA_MEMORY_DESIGN.md`、`docs/M15D_1_BACKEND_PROMPT.md`  
> **適用對象**：開發者、開源貢獻者，以及協作 AI（OpenClaw / Antigravity）

---

## 1. 架構總覽與模組依賴規則

W.A.S.A.T. 採用 **「模組化單體後端（Modular Monolith）＋ 內部事件匯流排（EventBus）＋ 純 SPA 前端（含 WebGL2 2.5D 夥伴引擎）＋ 反向 WebSocket 硬體閘道」** 架構。這能在保持單一專案好部署的同時，徹底杜絕跨模組循環依賴與義大利麵程式碼。

### 1.1 端到端資料流圖

```text
[Web Warm SPA + Iki WebGL2]  [Host presence_agent.py]  [(P2A/2.6) Discord Img/PDF]  [(P2A) Google]  [(P2B) HoloCubic]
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
     | - ToolSelector|----->| - Timeline CRUD |      | - Daily Series    |
     | - Continuity  |----->| diary/ habits/  |      +---------+---------+
     | - Attachments |----->| notifications/  |                |
     | - 5-Layer Mem |      +--------+--------+      +---------+---------+
     | - Safe Forget |               |  ^ (Pull)     | presence/ (M13C)  |
     +---+---+-------+               |  |            | - Host Heartbeat  |
         |   |                       |  |            | - Break Engine    |
         |   v                       |  |            | - O(1) Cache Read |
         | +------------------+      |  |            +---------+---------+
         | | decision/        |      |  |                      v
         | | - Gate 1-3       |      v  |                      v
         | | - Gate 4 Avatar  |   +-----------------------------------------------+
         | +--------+---------+   |     core/ (EventBus + ScheduleVerdictCache)   |
         v          v             +-------+---------------+---------------+-------+
     +------------------+                 |               |               |
     | llm/ (M13D/14B.1)|                 v               v               v
     | - Role Router    |         +--------------+ +-------------+ +---------------------+
     | - OpenAI/LiteLLM |         | cubic_gateway| | proactive/  | | integrations/google |
     | - SystemOne      |         | - 5-State Hub| | reports/    | | - Push (EventBus)   |
     | - Embedding      |         | - BREAK_COMP | | memory_     | | - Pull (APScheduler)|
     +------------------+         | - Ack -> IDLE| | consolid.   | +---------------------+
                                  +--------------+ | (Dual-Track)|
                                                   | discord/    |
                                                   +-------------+
```

### 1.2 嚴格模組依賴矩陣（防循環引用）

| 模組 | 允許依賴的內部模組 | 嚴格禁止依賴 |
| :--- | :--- | :--- |
| `core/` | 無（最底層基礎設施，含 `locks.py` 跨模組共享鎖、`migrations.py`、`schedule_verdict_cache.py` 純記憶體快取含失敗冷卻負快取） | 禁止 import 任何業務模組 |
| `llm/` | `core/`（含 `embedding_client.py` 呼叫 OpenAI 相容 `/embeddings`、`decision_client.py` 原生 System One、`roles.py` 統一五角色解析、`text_utils.py`） | `agent/`, `decision/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `decision/` *(M14B / M15C-Iki-2)* | `core/`, `llm/`（Gate 1–3 決策閘門、Gate 4 夥伴表情動作導演 `avatar_director.py` 與動態能力表 `avatar_capabilities.py`、System One 與 Chat JSON 雙協議、訂閱 `ScheduleDeskVerdictRequestedEvent` 背景預熱快取） | `agent/`, `proactive/`, `presence/`, `finance/`, `scheduler/`, `habits/`, `diary/`, `notifications/`, `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/` |
| `notifications/` *(P2.5 — M13A / M15B-3)* | `core/`（發佈 `NotificationAckedEvent` 含 `source_type` / `source_id`；訂閱 `ScheduleChangedEvent` 自動核銷對應待辦提醒） | `agent/`, `llm/`, `decision/`, `finance/`, `scheduler/`, `cubic_gateway/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `memory_consolidation/` |
| `finance/` | `core/`（可向 `EventBus` 發佈 `TransactionRecordedEvent`） | `agent/`, `decision/`, `cubic_gateway/`, `scheduler/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `scheduler/` *(M15B-3)* | `core/`（發佈排程含 `status` 與番茄鐘事件；訂閱 `NotificationAckedEvent` 自動勾選對應 `reminder` 待辦） | `agent/`, `decision/`, `cubic_gateway/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `habits/` *(P2A)* | `core/`（可向 `EventBus` 發佈習慣事件） | `agent/`, `decision/`, `cubic_gateway/`, `llm/`, `finance/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `goals/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `goals/` *(M15K)* | `core/`（6×3 母子目標樹 CRUD、`review_goals` 2 層防環與 `build_goal_reflection_anchor` 慢想＋總結信錨點組裝，純 SQL 不依賴 `reports/`） | `agent/`, `decision/`, `cubic_gateway/`, `llm/`, `finance/`, `scheduler/`, `habits/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `presence/` *(P2.5 — M13C / M14B)* | `core/`（含唯讀 `schedule_verdict_cache.py`、發佈 `BreakTriggeredEvent` / `BreakUpdatedEvent` / `BreakEndedEvent` / `ScheduleDeskVerdictRequestedEvent`、訂閱 `NotificationAckedEvent`）、`notifications/`（寫入微休息履約紀錄 `source_type='break'`）、`scheduler/`（可選檢查番茄鐘與外出行程） | `agent/`, `llm/`, `decision/`, `cubic_gateway/`, `finance/`, `habits/`, `diary/`, `proactive/`, `reports/`, `channels/`, `integrations/`, `memory_consolidation/` |
| `diary/` *(P2A)* | `core/`（新增/更新/刪除日記時向 `EventBus` 發佈 `MemoryIndexRequestedEvent` / `MemoryDeleteRequestedEvent`）、`llm/`（`feedback.py` 呼叫 Worker 生成獨立頁邊批註，絕不 import `agent/`） | `agent/`, `decision/`, `cubic_gateway/`, `finance/`, `scheduler/`, `habits/`, `presence/`, `proactive/`, `channels/`, `integrations/`, `reports/`, `notifications/`, `memory_consolidation/` |
| `agent/` | `core/`（發佈 `UserRepliedEvent` 與訂閱向量索引事件）、`llm/`、`decision/`（Gate 1/2/4）、`finance/`（透過 Tool）、`scheduler/`（透過 Tool）、`habits/`（透過 Tool）、`goals/`（M15K 透過目標與慢想錨點 Tool，絕不 import `reports/`）、`diary/`（透過 Tool）、`notifications/`（透過工具與唯讀待處理通知摘要）；內含 `attachments.py`, `vision_bridge.py`, `tool_selector.py`, `continuity.py`, `history_sanitize.py`, `goal_tools.py` | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/`（**嚴禁連註解／字串出現該詞，受 `test_m13b_1_memory_dreaming.py:357` 斷言保護！**）, `presence/`（通知與外部同步一律透過 `EventBus` 發佈） |
| `proactive/` *(P2A / M13C.2 / M14B / M15C-Iki-2)* | `core/`（訂閱 `ReminderTriggeredEvent`）、`llm/`、`decision/`（Gate 3 語意桌前與 Gate 4 主動推播表情）、`agent/`（讀取人設、畫像與 L1 靜默規則）、`notifications/`（寫入獨立通知表，不污染對話串）、`scheduler/`（含進行中行程與番茄鐘守衛）、`habits/`（讀取今日未完成習慣）、`presence/`（M13C.2 新增：唯讀查詢在席狀態）、`finance/`（唯讀）、`diary/`（選配唯讀） | `cubic_gateway/`, `channels/`, `integrations/`, `reports/`, `memory_consolidation/`（一律透過 `EventBus` 推播） |
| `reports/` *(P2A / M14A / M15H-1 / M15K)* | `core/`（發佈 `ProactiveMessageEvent`）、`llm/`、`agent/`（唯讀讀取人設／畫像，及 M14A 唯讀讀取當月待清理附件摘要與統計）、`notifications/`、`finance/`（唯讀整合財報／匯率／多帳戶投資估值）、`scheduler/`（唯讀聚合＋目標一鍵轉建排程）、`habits/`（唯讀聚合＋目標一鍵轉建習慣與即時進度連動）、`goals/`（M15K 母子目標樹與慢想錨點單一真相來源）、`diary/`（選配唯讀）、`settings/`（唯讀系統設定）；跨表讀取 `memory_briefs` / `people_entities` / `open_loops` / `user_profile_facts` 一律以唯讀 SQL 查詢（嚴禁匯入 `memory_consolidation/`） | `cubic_gateway/`, `channels/`, `integrations/`, `memory_consolidation/`, `presence/`, `decision/` |
| `memory_consolidation/` *(P2.5 — M13B / M15D-1)* | `core/`（發佈向量索引/刪除事件）、`llm/`（背景 Worker）、`agent/`（唯讀人設/畫像/對話與寫入 L1 候選）、`diary/`、`notifications/`、`scheduler/`、`habits/`、`finance/`（唯讀）；採雙軌做夢（`dreamer.py` 層 A 共用 ＋ `dreamer_policies.py` 層 B 按 `persona_id` 獨立演化） | `cubic_gateway/`, `channels/`, `integrations/`, `proactive/`, `reports/`, `presence/`, `decision/` |
| `cubic_gateway/` | `core/`（訂閱 `EventBus`，含 `UserRepliedEvent`、`NotificationAckedEvent`、`BreakTriggeredEvent`、`BreakUpdatedEvent`、`BreakEndedEvent`） | `agent/`, `llm/`, `decision/`, `proactive/`, `channels/`, `integrations/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `integrations/` *(P2A)* | `core/`（訂閱 `EventBus`）、`scheduler/`（拉取寫入時傳 `emit_event=False` 防迴圈）、`habits/`（唯讀帶截止日習慣） | `agent/`, `llm/`, `decision/`, `cubic_gateway/`, `channels/`, `proactive/`, `diary/`, `reports/`, `notifications/`, `presence/`, `memory_consolidation/` |
| `channels/` *(P2A / M14A / M15C-Iki-3 / M15D-1)* | `core/`（訂閱 `EventBus`、發佈 `UserRepliedEvent`）、`agent/`（含呼叫 `agent/attachments.py` 儲存 Discord 圖片與 PDF 附件及收發 `discord.File`）、`scheduler/`、`finance/`、`habits/`、`notifications/`（`reactions.py` 3-tuple 快取含 `persona_id`，並透過獨立 SQLite 短連線寫入 `interaction_signals`，不依賴 `memory_consolidation/`） | `cubic_gateway/`, `proactive/`, `integrations/`, `reports/`, `presence/`, `memory_consolidation/`, `decision/` |

> **核心架構原則**：
> 1. **連線與五角色解耦（M13D）**：供應商連線池（`llm_providers`）專注管理 `base_url`、`api_key` 與 `/v1/models` 探測清單；五個業務角色（`chat` / `worker` / `embedding` / `vision` / `decision`）透過統一路由表（`llm/roles.py`）指派「哪個供應商＋哪顆模型」，徹底消滅重複設定與重複建供應商的痛點。
> 2. **多模態黃金混合與 10 檔混傳治理（M14A / M15C-Iki-3 / 3.1）**：
>    - 附件實體存於 `data/attachments/YYYY-MM/`（禁止存入 SQLite BLOB，且受 `.gitignore` / `.dockerignore` 永久隔離），SQLite 僅存輕量中繼資料、`file_category`（6 類枚舉）與 `extracted_text`。
>    - 採 **方案 C（黃金混合）**：獨立 `vision` 模型先產出高精準結構化視覺摘錄與分類 $\to$ 再交由 `chat` 主模型以完整人設與工具執行記帳／排程；同模型單圖走直連 Fast Path 並具備 HTTP 400 自動降級。
>    - **10 檔混傳與夥伴回傳（M15C-Iki-3 / 3.1）**：單輪統一放寬至 **10 個混合附件**（圖片 $> 4$ 張強制分批每批 4 張視覺轉錄、合併摘錄總預算 `24,000` 字公平截斷）；支援 `send_attachment` 與 `message_attachment_refs` 讓夥伴於 Web 與 Discord 主動回傳已存收據／海報／PDF。
>    - **30 天原檔自動清理 ＋ 釘選保護 ＋ 月報主動詢問**：未釘選（`is_pinned = 0`）附件滿 30 天後自動刪除實體檔案並永久保留 `extracted_text`；每月月報主動列出上月未釘選檔案分類清單詢問使用者是否要標記「重要不可刪」。
> 3. **選配決策閘門四道關卡與雙協議（M14B / M14B.1 / M15C-Iki-2）**：
>    - 統一由 `decision_api_protocol`（`auto` / `systemone` / `chat_json`）自動適配原生 **System One (`/v1/systemone`)** 零輸出 Token 平行問卷與通用 **OpenAI Chat JSON**，嚴格 Fail-Open（未設定或逾時即退回既有全功能流程）且具 **10 分鐘失敗冷卻負快取**。
>    - 涵蓋 **Gate 1（9 域工具分流＋5 大硬鎖＋條件召回＋讀空氣）**、**Gate 2（安全遺忘同輪防偷跑＋$\ge 0.90$ 確認鎖）**、**Gate 3（語意桌前靜默＋零阻塞快取）**、**Gate 4（`2.5s` 逾時夥伴 2.5D 表情動作導演，含零成本啟發式降級與動態能力無限擴展）**。
>    - **多輪活躍狀態鎖優先於模型猜測**：5 項 $< 1\text{ms}$ SQLite/記憶體硬鎖保證待確認草稿、待執行遺忘計畫、近 6h 待處理通知、番茄鐘／前輪工具黏著與本輪附件域絕不被誤切，且 `save_user_preference` 永遠常駐。
>    - **AST 紅線與背景 tick 零阻塞**：`presence/` 絕不 import `decision/` 或 `llm/`，只從 `core/schedule_verdict_cache.py` 做 $O(1)$ 讀取並透過 `EventBus` 非阻塞預熱。
> 4. **通知與對話解耦＋在席橋接（M13A / M13C.2）**：日常主動陪伴、排程到點提醒、月報摘要與微休息履約紀錄統一寫入獨立模組 **`notifications/`**（`notifications` 資料表），由獨立通知中心與浮動 Toast 直接提供 `[✓ 做了]` / `[✕ 沒做]` 確認；護眼微休息另可經由 `proactive/break_bridge.py` 轉人設對話寫入今日主串。
> 5. **提醒與待辦雙向解耦聯動（M15B-3）**：透過 `NotificationAckedEvent` $\leftrightarrow$ `ScheduleChangedEvent` 雙向對齊，Discord `#notify` 按 `✓ 做了` 自動勾選待辦並同步 Google Tasks，反之於網頁待辦打勾也自動清零鈴鐺未讀數（防無窮迴圈）。
> 6. **Discord `#notify` 與 `#chat` 職責分離（M13A / M13C.2）**：`#notify` 專職單行純通知推送（支援 Emoji 核銷）與記帳確認卡片（禁止於 `#notify` 觸發 Agent 聊天回話）；`#chat` 專職自然對話（分段氣泡輸出＋自然提及完成時自動核銷對應通知）。
> 7. **Web & Discord 每日主對話按人格隔離（M13A $\to$ M15D-1 升級為方案甲）**：Web 與 Discord 共用同一 `channel="main"` 邏輯機制；於 Docker 啟動與跨當地 04:00 換日線（且靜置 $\ge 2$ 小時）自動封存昨日對話；自 M15D-1 起改採**方案甲**，今日每位人格各自持有獨立未封存 `channel='main'` 主串，同日切換不封存前任主串以保護未確認 HITL 草稿與無縫續聊。
> 8. **零同步迴圈與非阻塞向量索引**：`agent/` 操作排程／習慣一律經由 `service.py` 發佈事件；`integrations/google/pull_service.py` 拉取寫入一律帶 `emit_event=False`；`diary/` 與 `agent/` 寫入向量索引皆透過 `EventBus` 以獨立短連線背景完成。
> 9. **情境靜默守衛零 Token 原則（M13B-1 / M13C.2 / M14B）**：`proactive/context_guard.py` 在呼叫 Worker LLM 之前，直接查 SQLite 進行中行程、番茄鐘狀態、`app_settings` 桌前白名單關鍵字、L1 `user_profile_facts` 的 `category='proactive'` 規則（`desk_work_keywords` / `away_schedule_keywords`），並唯讀整合 `presence/engine.py` 在席狀態；M14B 起僅對**未知灰色標題**查詢 Gate 3 並寫入快取（整場行程最多判 1 次）。
> 10. **使用者明示壓倒一切（`user_explicit > auto_inferred`）**：任何背景 L4 做夢萃取絕不可覆寫使用者親手建立或明確指定的 `user_profile_facts`、`people_entities` 與 `relationship_policies`。
> 11. **安全遺忘兩階段鐵律（M13B-2 / M13D.1 / M14B Gate 2 / M15D-1）**：遺忘計畫須先唯讀盤點並取得使用者明確確認；執行時必先鎖定 `CONSOLIDATION_LOCK`、僅依 ID 清理、寫入不可逆雜湊墓碑（全面覆蓋做夢、向量重建與混合檢索）並驗證檢索已刷新；M14B 新增同輪禁偷跑與 Decision 客觀確認鎖（$\ge 0.90$）；M15D-1 維持**跨所有人格全域清理**。
> 12. **在席感測零侵入與隱私最小化（M13C）**：`tools/presence_agent.py` 採純標準庫實作，**只讀取作業系統「距上次輸入秒數 (`idle_sec`)」與「是否全螢幕 (`is_fullscreen`)」**，絕不側錄鍵盤按鍵、滑鼠座標、視窗標題或螢幕畫面；僅透過本機 HTTP POST 送往 `localhost`。
> 13. **健康優先可選開關（M13C）**：`break_pause_during_fullscreen` 與 `break_pause_during_pomodoro` 皆為獨立設定開關（**預設皆為 `false`**，確保不會因打遊戲或長時間專注而犧牲護眼與久坐健康）。
> 14. **多人格三層記憶隔離（M15D，本次執行）**：
>     - **單一 SQLite 零拆庫**：客觀生活現實（`user_profile_facts`, `people_entities`, `memory_briefs`, `diary_entries`, 排程、習慣、附件、記帳）全人格共用（**層 A**）。
>     - **按 `persona_id` 嚴格隔離關係與脈絡（層 B）**：`conversations` 採方案甲（同日切換不封存前任主串）；`relationship_policies` 重建為 `persona_id INTEGER NOT NULL DEFAULT 1` ＋ `UNIQUE(persona_id, policy_key)`（**不加 SQLite 硬 FK** 兼容既有空表裸 SQL 測試），8 條上限與 5 條 `paused` GC 嚴格按 `persona_id` 隔離；`interaction_signals` 標記 `persona_id`；`personas` 新增選配 `avatar_pack_id`。
>     - **跨人格極簡交接背景 ＋ 舊串防串味 ＋ L4 雙軌做夢**：新切入人格於新串前 6 則自動獲得稍早另一位夥伴處理事項的唯讀事實交接（附硬性禁模仿口癖護欄）；L4 做夢維持單一全域 Watermark，先跑 1 次客觀中性層 A 整理（不注入任何 SOUL），再僅對本輪有活動的 `persona_id` 各自獨立覆盤層 B 策略；安全遺忘維持全域清理。
> 15. **2.5D WebGL2 單實例浮動頭像與自定義資源隔離（M15C-Iki-1）**：全面採用 `zeikar/iki`（精確鎖定穩定版 ＋ 線上 `esm.sh` 最新版雙軌切換），全站維護單一跨縫浮動圓形頭像（側邊欄 $\leftrightarrow$ 聊天室左界，搭配 `player.setView(...)` 頭肩特寫與極細鼠尾草綠番茄鐘進度環）；目錄區分 `official/`（進 Git）與 `custom/`（`.gitignore` 隔離、Docker 保留打包）。

---

## 2. 後端模組設計（`backend/` ＋ `tools/`）

後端採用 **Python 3.11+（Conda 環境 `wasat` ＋ `requirements.txt`）＋ FastAPI ＋ Pydantic v2 ＋ SQLite（`aiosqlite` / SQLAlchemy 2.0 Async）**。

### 2.1 目錄與檔案職責（含 M15D-1 減壓拆分後完整結構）

```text
start-wasat.bat                 # (M15B-3) Windows 雙擊一鍵啟動 Docker ＋ 背景無黑窗 presence_agent.py ＋ 開網頁
stop-wasat.bat                  # (M15B-3) Windows 一鍵停止 presence_agent.py 與 Docker 容器
tools/
├── presence_agent.py           # (M13C) 零外部依賴本機在席心跳代理（Windows Tier-1 ctypes 實測；macOS/Linux best-effort 備援）
└── setup-presence-autostart.bat# (M15B-3) Windows 開機自動啟動在席偵測捷徑設定器

backend/
├── requirements.txt            # 核心必裝套件（FastAPI, Pydantic, aiosqlite, APScheduler, httpx, openai, cryptography, pyyaml, discord.py, Pillow>=10.0.0, pypdf>=5.0.0, python-multipart）
├── requirements-optional.txt   # 重型或選配加速套件（litellm, sqlite-vec>=0.1.6；未安裝仍可由純 Python 餘弦引擎零報錯運作）
├── requirements-dev.txt        # 開發測試套件（pytest, pytest-asyncio, respx, ruff）
├── tests/                      # pytest 單元與 API 測試（全數使用記憶體 SQLite 與 Mock Firefly / Discord / Google / Embedding；含 AST 邊界與 test_repo_ignore_rules.py）
└── app/
    ├── main.py                 # 極簡 FastAPI 進入點（< 80 行紅線）
    ├── api_router.py           # 集中掛載所有模組 Routers
    ├── core/
    │   ├── lifespan.py         # FastAPI Lifespan 啟停管理（DB / 過去行程整理 / 跨日舊對話封存 / 雙向提醒待辦 EventBus 綁定 / Scheduler / Proactive / MonthlyReport / MemoryConsolidation / PresenceBreakEngine / CubicHub / Discord / GoogleSync / VectorMemory）
    │   ├── locks.py            # 跨模組共享鎖（CONSOLIDATION_LOCK ＋ per-conversation 串行鎖，避免做夢與安全遺忘併發寫入）
    │   ├── config.py           # Pydantic BaseSettings（讀取 .env，全面使用 pathlib.Path）
    │   ├── database.py         # SQLite 連線管理、WAL 模式與初始化入口（< 120 行）
    │   ├── migrations.py       # (M15D-1 抽出) 歷史 ALTER TABLE 與多人格 4 表無損遷移／回填（含 relationship_policies 重建）
    │   ├── schema_ddl.py       # 核心業務資料表與 FTS5 DDL（含 personas.avatar_pack_id, conversations.persona_id, notifications, memory_embeddings, message_attachments, message_attachment_refs）
    │   ├── schema_ddl_memory.py# (M13B 拆出) 五層記憶、日記、月報、通知、互動訊號（含 persona_id）與安全遺忘墓碑／計畫 DDL
    │   ├── security.py         # Fernet 對稱加密（資料庫內敏感 API Key / Bot Token / OAuth Token / Embedding Key 加解密與遮罩）
    │   ├── events.py           # 輕量級 Async EventBus（含 UserRepliedEvent、ProactiveMessageEvent.persona_id、NotificationAckedEvent 含 source_*、ScheduleChangedEvent 含 status、BreakTriggeredEvent / BreakUpdatedEvent / BreakEndedEvent、ScheduleDeskVerdictRequestedEvent、MemoryIndexRequestedEvent、MemoryDeleteRequestedEvent）
    │   ├── schemas.py          # 共用分頁、錯誤回應模型
    │   └── schedule_verdict_cache.py  # (M14B / M14B.1) (schedule_id, normalized_title) 行程桌前裁決純記憶體快取 ＋ 10 分鐘失敗冷卻負快取
    ├── llm/
    │   ├── base.py             # LLMClient 抽象介面與統一 Message/ToolCall 型別（Message 支援選填 content_parts；chat 支援選填 max_tokens / response_format）
    │   ├── text_utils.py       # (M13D.1/M14A/M14B) <think> 剝除、推理模型 400 temperature/response_format 自動重試判定與探測輔助
    │   ├── openai_client.py    # 預設路徑：官方 openai AsyncOpenAI SDK（支援本機 Ollama / LiteLLM Proxy 免 Key、多模態 content_parts 與選填 max_tokens/response_format 容錯）
    │   ├── litellm_client.py   # 進階選配：延遲載入 litellm（未安裝時優雅報錯；支援多模態 content_parts 序列化）
    │   ├── embedding_client.py # (M11B) 純 httpx 非同步呼叫標準 OpenAI 相容 POST {base_url}/embeddings（共用供應商或獨立外部 API，本機免 Key）
    │   ├── decision_client.py  # (M14B.1) 純 httpx 原生 System One (/v1/systemone) 呼叫與輕量探測客戶端
    │   ├── discovery.py        # 呼叫 GET {base_url}/models 探測模型清單，並解析 LiteLLM config.yaml
    │   ├── roles.py            # (M13D) 五角色模型路由解析、舊鍵平滑遷移與各角色獨立真實探測
    │   └── factory.py          # 統一 get_llm_client_for_role(db, role)（decision 4.0s 硬逾時）+ is_role_configured(db, role)（向後相容 get_llm_client_for_provider）
    ├── decision/               # (M14B / M14B.1 / M15C-Iki-2，僅依賴 core/ 與 llm/，每檔 <= 240 行)
    │   ├── __init__.py
    │   ├── schemas.py          # ToolDomain, TurnDecision, ForgetConsentVerdict, DeskScheduleVerdict, DecisionConfig (含 4 開關與 api_protocol)
    │   ├── prompts.py          # Gate 1 (多域+記憶召回+讀空氣+附件分類)、Gate 2 (遺忘確認)、Gate 3 (桌前行程) 極簡 JSON Prompt
    │   ├── parser.py           # <think>/fence 剝離、JSON 容錯提取、Domain 同義詞與白名單正規化
    │   ├── systemone_adapter.py# (M14B.1) Gate 1–3 原生 System One 平行問卷適配器
    │   ├── service.py          # 4.0s 硬逾時保護、角色啟用檢查、Gate 1–3 雙協議分流、記憶體追蹤環形緩衝與 Fail-Open
    │   ├── avatar_schemas.py   # (M15C-Iki-2) AvatarCapabilityItem, AvatarCapabilitiesPayload, AvatarCue
    │   ├── avatar_capabilities.py # (M15C-Iki-2) 動態 .iki 能力註冊表持久化與未來新表情自動補描述
    │   ├── avatar_director.py  # (M15C-Iki-2) Gate 4 夥伴表情與動作導演（System One / Chat JSON / 啟發式三軌）
    │   └── router.py           # /api/v1/decision/{config,recent,avatar-capabilities}
    ├── notifications/          # (Phase 2.5 — M13A / M15B-3) 獨立通知中心與履約統計核心（支援 source_type='break'；訂閱 ScheduleChangedEvent 雙向核銷）
    │   ├── schemas.py          # NotificationItem, NotificationAckRequest, NotificationStatsResponse
    │   ├── service.py          # 建立通知、惰性過期結算(expired)、確認/關閉(done/dismissed)、模糊核銷、訂閱 ScheduleChangedEvent 與 30 天履約統計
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
    │   ├── drafts.py           # 兩階段記帳草稿 CRUD（含 conversation_id 隔離、帳戶原生幣別繼承、後綴正規化，及 BUG-012 過期與重開舊草稿自動清理）
    │   ├── draft_helpers.py    # (M13C.2) 記帳草稿正規化與清理輔助
    │   ├── transactions.py     # 近期交易查詢（30 天上限、過濾初始餘額）、一鍵刪除錯帳，及 GET/PUT 合併更新與 PATCH 已入帳交易
    │   ├── service.py          # 記帳寫入（支出/收入/轉帳）、依幣別統計聚合（含 M15B-1 daily_series）、發佈事件
    │   └── router.py           # /api/v1/finance/*
    ├── scheduler/
    │   ├── engine.py           # APScheduler AsyncIOScheduler 封裝（由 FastAPI lifespan 單一啟停，統一 UTC 比對，觸發 ReminderTriggeredEvent）
    │   ├── pomodoro.py         # UTC 牆鐘番茄鐘狀態機 + 背景 1 秒非同步 Tick 迴圈，即時透過 EventBus 推播進度
    │   ├── service.py          # 排程、待辦、提醒 CRUD（支援 emit_event=True/False 防迴圈，substr 日期篩選，附 synced_providers，含過期舊行程一次性整理輔助；M15B-3 訂閱 NotificationAckedEvent 自動勾選對應 reminder 待辦）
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
    ├── reports/                # (Phase 2A / M14A / M15D-1) 月度自動總結報表引擎
    │   ├── schemas.py          # 月報結構化指標（多幣別隔離財務、時間線/番茄鐘、每日/週習慣、日記心情、M14A 附件分類統計）與報表回應模型
    │   ├── aggregator.py       # 跨模組唯讀資料聚合（M14A 納入附件分類與 30 天待清理詢問清單）
    │   ├── service.py          # 呼叫 worker 角色 LLM 套用人設生成月度總結（M15D-1 鎖定 persona_id 防競態）、持久化至 monthly_reports 與寫入 notifications 推播
    │   ├── scheduler.py        # 每月 1 號 09:00（使用者時區）排程 ＋ Docker 晚開啟動補跑檢查（冪等防重複）
    │   └── router.py           # /api/v1/reports/*
    ├── proactive/              # (Phase 2A / M13A / M13B-1 / M13C.2 / M13D.1 / M14B / M15C-Iki-2 / M15D-1) 主動提醒、到點提醒、情境靜默守衛與錯誤診斷
    │   ├── schemas.py          # 陪伴規則（支援 interval/daily/weekly/monthly/cron、desk_only）、免打擾、桌前白名單與 Worker 設定模型
    │   ├── prompt_builder.py   # 生活上下文組裝器
    │   ├── context_guard.py    # 選項 B 桌前行程白名單 ＋ L1 規則聯動 ＋ 番茄鐘 ＋ 在席狀態 ＋ M14B Gate 3 未知標題語意裁決
    │   ├── reminders.py        # 訂閱 ReminderTriggeredEvent 轉人設提醒寫入 notifications 並發佈 ProactiveMessageEvent
    │   ├── break_bridge.py     # (M13C.2) 護眼微休息轉人設對話寫入今日主串之橋接器
    │   ├── helpers.py          # (M15D-1 納入記載) 主動陪伴輔助函式
    │   ├── service.py          # 規則 CRUD（移除預設重複之 90m 喝水規則）、跨午夜免打擾、情境守衛檢查、錯誤診斷、生成前鎖定 persona_id、worker 角色 LLM 生成寫入 notifications、連動 Gate 4 表情並發佈 ProactiveMessageEvent
    │   ├── scheduler.py        # 將啟用中的 proactive_rules 同步註冊至 APScheduler
    │   └── router.py           # /api/v1/proactive/*
    ├── memory_consolidation/   # (Phase 2.5 — M13B-1/2 / M13D.1 / M15D-1) L4 雙軌做夢覆盤、一鍵去重清理、按人格隔離 CRUD 與 Markdown 記憶匯出
    │   ├── schemas.py          # 整理狀態、簡報、人物、策略與實體 CRUD 模型
    │   ├── signals.py          # interaction_signals 寫入與批次讀取輔助（M15D-1 含 persona_id）
    │   ├── digest.py           # 每日自動日誌（auto_digest）彙整生成（M15D-1 標註人格名）
    │   ├── prompts.py          # 做夢覆盤 Prompt 模板
    │   ├── context_loader.py   # (M15D-1 納入記載) 做夢上下文載入器
    │   ├── overview.py         # 總覽查詢聚合（brief / people / policies / pending stats，支援 persona_id 過濾）
    │   ├── store.py            # 層 A 事實、人物與簡報持久化與 user_explicit 保護（re-export apply_inferred_policies）
    │   ├── policy_store.py     # (M15D-1 抽出) 層 B relationship_policies 寫入、按 persona_id 隔離之 8 條上限與 5 條 paused GC
    │   ├── dreamer.py          # 層 A 客觀中性覆盤主流程（CONSOLIDATION_LOCK、4h 冷卻、快慢雙通道）＋ 單一 Watermark 原子推進
    │   ├── dreamer_policies.py # (M15D-1 抽出) 層 B 依本輪有活動之 persona_id 各自獨立覆盤相處策略
    │   ├── cleanup.py          # (M15D-1) 一鍵去重清理（支援按 persona_id 隔離）
    │   ├── scheduler.py        # 每日當地 03:30 排程 ＋ Docker 啟動補跑檢查
    │   ├── crud.py             # 人物檔案與相處策略 CRUD（全面支援 persona_id 隔離過濾）
    │   ├── exporter.py         # Markdown 記憶備份包匯出（支援 persona_id 過濾）
    │   └── router.py           # /api/v1/memory/consolidation/*
    ├── channels/               # (Phase 2A / M13A / M13B-1 / M13C.2 / M14A / M15C-Iki-3 / M15D-1 減壓拆分) 外部隨身通訊通道
    │   └── discord/
    │       ├── schemas.py      # Discord 設定、執行狀態與測試推播 Pydantic 模型
    │       ├── config.py       # 讀寫加密 Bot Token、Allowlist User ID、推播/對話頻道與啟用開關
    │       ├── views.py        # Embed 建構器與 HITL 互動按鈕（警告前置鎖定），延遲匯入 discord
    │       ├── commands.py     # 6 顆零 Token Slash Commands (/help, /summary, /habit, /today, /pomo, /new；/new 僅輪替當前人格主串) 與白名單守衛
    │       ├── message_handler.py # 收訊路由（依當前啟用人格取今日主串）、#notify 靜默過濾、#chat 分段氣泡發送、記帳草稿卡導流至 #notify、收發圖片/PDF (discord.File) 與純傳圖免打字
    │       ├── notify_dispatch.py # (M13C.2) #notify 單行純通知派送與 Emoji 核銷連動
    │       ├── reactions.py    # (M15D-1 抽出) 3-tuple (local_id, snippet, persona_id) 快取、DB 反查 persona_id 與 Emoji 核銷／寫入 interaction_signals
    │       ├── manager.py      # 非同步 Bot 生命週期管理器與 EventBus 訂閱推播至 #notify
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
    │       ├── pull_service.py # 增量拉取 Google Calendar & Tasks、etag 比對與防迴圈本地寫入（emit_event=False）
    │       ├── scheduler.py    # APScheduler 週期性雙向拉取排程註冊與動態重載
    │       └── router.py       # /api/v1/integrations/google/*（OAuth Callback 採 302 Redirect 回前端，零 HTML）
    ├── agent/                  # (M15D-1 嚴守單檔 <= 300 行，loop.py 維持 <= 299 行)
    │   ├── loop.py             # 受控對話迴圈（附件落盤與視覺橋接提前至 Gate 1 前；可選自動語意召回、前情／交接、單輪多草稿、分段氣泡切分與防時間戳回音剝離）
    │   ├── sync_runner.py      # (M14B) 從 loop.py 抽出之同步執行輔助以減壓檔案長度
    │   ├── bubbles.py          # 分段氣泡安全切分器（保護程式碼塊/表格；安全空行 \n\n 備援切分）與防時間戳回音正則剝離
    │   ├── daily_rotation.py   # (M15D-1) 方案甲按 (channel='main', persona_id) 獨立今日主串、啟動/04:00 惰性封存輪替（re-export build_previous_day_context_block）
    │   ├── continuity.py       # (M15D-1 抽出) 同人格昨日前情 ＋ 跨人格夥伴交接背景（含防模仿口癖護欄）
    │   ├── history.py          # 40 筆滑動視窗（僅 user 加當地 [MM/DD HH:MM] 前綴；近 3 則 assistant 保留 |||；附有 message_attachments 附加單行標記）與 persona_id 寫入
    │   ├── history_sanitize.py # (M15D-1 抽出) 殘缺 tool_calls 成對修復與開頭孤兒 tool 修剪
    │   ├── conversations.py    # 歷史會話封存/隱藏、改名與刪除（附 persona_id/persona_name；100% 保護 L1 記憶、同步清理向量索引並連動清理硬碟附件原檔）
    │   ├── context_blocks.py   # 五層記憶精簡動態上下文組裝（relationship_policies 嚴格按 persona_id 過濾）
    │   ├── attachments.py      # (M14A) 附件核心管理
    │   ├── attachment_media.py # (M14A/M14B 拆分) Pillow EXIF 轉正縮圖、pypdf 抽字與掃描頁圖處理
    │   ├── attachment_governance.py # (M14A/M14B 拆分) 30 天到期原檔清理、孤兒暫存清理與釘選保護邏輯
    │   ├── vision_bridge.py    # (M14A / M15C-Iki-3.1) 方案 C 黃金混合視覺橋接、10 檔混傳、>4 圖分批每批 4 張、24,000 字摘錄預算與 file_category 分類標記
    │   ├── attachment_tools.py # (M14A / M15C-Iki-3) Agent 工具：pin_attachment、list_attachments（預設過濾 message_id IS NOT NULL）與 send_attachment（夥伴主動回傳圖片／PDF）
    │   ├── attachment_router.py # (M14A) /api/v1/agent/attachments 上傳、預覽、釘選／分類更新與清理端點
    │   ├── tool_definitions.py # 28 顆工具 Schema 定義
    │   ├── finance_schemas.py  # (M14B) 從 tool_definitions.py 抽出之財務工具 Schema
    │   ├── tool_selector.py    # (M14B) 9 大工具域動態篩選器（整合 Gate 1 結果、5 項硬鎖與 feature_* 模組開關）
    │   ├── tools.py            # 工具執行派發註冊表（含 feature_habits_enabled 與 feature_diary_enabled 雙重攔截）
    │   ├── finance_tools.py    # 記帳提案工具實作（propose_transaction，及 list_recent_transactions / update_transaction）
    │   ├── notification_tools.py # acknowledge_notification 工具（於 #chat 自然提及已完成時核銷待處理通知）
    │   ├── schedule_tools.py   # create_schedule、list_schedules、update_schedule、complete_schedule、delete_schedule、start_pomodoro、get_pomodoro_status
    │   ├── profile_tools.py    # L1 長期用戶偏好寫入（save_user_preference，永遠常駐）與精準刪除（delete_user_preference）
    │   ├── habit_tools.py      # list_habits、create_habit（含 frequency_type, target_per_week, end_date）與 log_habit
    │   ├── diary_tools.py      # write_diary 與 search_diary 工具實作（依 feature_diary_enabled 生效）
    │   ├── forget_tools.py     # (M13B-2 / M14B Gate 2) plan_forget_memory 與 execute_forget_plan 兩階段安全遺忘工具（含同輪禁偷跑與 Decision >= 0.90 確認鎖）
    │   ├── persona.py          # 多人格 Markdown CRUD（M15D-1 含 avatar_pack_id、刪除安全清理與舊會話續聊防串味鎖）、分段氣泡語氣規則、即時番茄鐘與待處理通知摘要注入
    │   ├── memory.py           # L1 用戶畫像 CRUD（含 PATCH/DELETE、僅載入 status='active'）+ 統一搜尋入口（呼叫 hybrid_search）
    │   ├── tombstones.py       # (M13B-2 / M13D.1) 不可逆 SHA-256 防寫回墓碑建立與比對邏輯（覆蓋做夢、向量重建與混合檢索）
    │   ├── forget_service.py   # (M13B-2 / M15D-1) 兩階段安全遺忘管線（維持跨所有人格全域遺忘、鎖定 CONSOLIDATION_LOCK、依 ID 清理、寫墓碑與刷新檢索驗證）
    │   ├── semantic_schemas.py # (M11B) 語意記憶設定與狀態模型
    │   ├── semantic_config.py  # (M11B / M13D) 語意記憶設定讀寫、遮罩防覆寫與引擎狀態偵測（sqlite-vec vs python-cosine）；透過 roles.py 統一解析 Embedding 連線
    │   ├── vector_index.py     # (M11B) 向量 BLOB 序列化與雙引擎相似度檢索輔助
    │   ├── vector_memory.py    # (M11B) 雙引擎向量索引、EventBus 非阻塞背景寫入/清理、批次補建/重建索引
    │   ├── hybrid_search.py    # (M11B / M15D-1) FTS5/LIKE ＋ 向量餘弦 RRF 混合召回、批次 JOIN 附「與 <人格名> 的對話」、可開關自動語意召回 Top-3
    │   ├── semantic_router.py  # (M11B) /api/v1/agent/memory/semantic/* 設定、測試、重建與清空端點
    │   ├── schemas.py          # 對話請求/回應與 SSE 串流事件格式
    │   └── router.py           # /api/v1/agent/*
    ├── cubic_gateway/
    │   ├── protocol.py         # WebSocket 封包 Pydantic 模型（含 BREAK_COMPANION 第五態，AGENT_NOTIFY 含 notification_id，Unicode 截斷）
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

### 2.2 雙軌 LLM 抽象層、統一供應商連線池、五角色模型路由與雙協議 Decision（`llm/` + `settings/providers.py` + `role_router.py`）

為兼顧「開源新手開箱即用」、「本機模型（Ollama / LiteLLM Proxy）零摩擦接入」與「進階玩家多模型與背景成本控制」，所有上層邏輯一律只呼叫 `LLMClient`（對話）、`EmbeddingClient`（向量）或 `decision_client.py`（原生 System One）：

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

- **路徑 A（`provider_mode = "openai_compatible"`，預設）**：使用 `openai.AsyncOpenAI(base_url=..., api_key=...)`，原生支援 OpenAI、DeepSeek、Gemini OpenAI 相容端點、**本機 Ollama（`http://localhost:11434/v1`）**與 **本機 LiteLLM Proxy（如 `http://127.0.0.1:8989/v1`）**；支援 `content_parts` 多模態、`max_tokens`（400 自動轉 `max_completion_tokens`）、`temperature`/`response_format` 400 自動重試與 `<think>` 剝除（`llm/text_utils.py`）。
- **路徑 B（`provider_mode = "litellm"`，選配）**：獨立列於 `backend/requirements-optional.txt`，程式內以延遲 `import litellm` 載入，未安裝時預設環境可零報錯啟動。
- **本機端點免金鑰放行**：當 `base_url` 指向 `localhost`、`127.0.0.1`、`::1` 或 `host.docker.internal` 時，若 `api_key` 為空，後端自動填入佔位字串（如 `"local-no-key"`），**嚴禁誤報 `API key is not configured`**（對話與 Embedding 端點皆適用）。
- **表單即時探測（Inline Probe）**：`POST /api/v1/settings/test-llm`、`POST /api/v1/settings/providers/fetch-models`、`POST /api/v1/agent/memory/semantic/test` 與 **`POST /api/v1/settings/model-roles/{role}/test`** 皆接受請求 body 直接傳入當下表單值（傳入遮罩值或省略才回退讀取 SQLite）。
- **統一供應商連線池（`llm_providers`）**：管理一組或多組供應商的 `name`、`provider_mode`、`base_url`、`api_key_encrypted`、`cached_models_json`。一般用戶僅需建立 **1 組供應商**（OpenAI / Gemini / Ollama / LiteLLM Proxy）；需要跨廠商混搭（如 DeepSeek 聊天 ＋ 本機 Ollama Embedding）時可選擇性新增第 2 組。
- **五角色統一路由（M13D / M14B.1 — `llm/roles.py` & `llm/factory.py`）**：
  - `ModelRole = Literal["chat", "worker", "embedding", "vision", "decision"]`
  - `chat`：主對話 Agent（必填；跟隨當前啟用中之 `llm_providers` 與 `default_model`，亦可直接在角色表切換）。
  - `worker`：背景輕量任務（`60s` 逾時；主動陪伴、護眼橋接、日記批註、月報、L4 夜間做夢；留空時平滑跟隨 `chat`）。
  - `embedding`：L2 語意向量記憶（呼叫 `POST {base_url}/embeddings`，純用 `httpx.AsyncClient` 零 PyTorch 依賴；由 `semantic_config.py` 透過 `roles.py` 統一解析）。
  - `vision`：圖片與 PDF 多模態閱讀（`60s` 逾時；留空時平滑跟隨 `chat`）。
  - `decision`：前置決策與表演導演閘門（`4.0s` 硬逾時；支援 `auto` / `systemone` / `chat_json` 雙協議判定，可適配原生 **System One `/v1/systemone`** 零輸出 Token 平行問卷，或標準 OpenAI Chat JSON 介面；留空時代表未啟用；`is_role_configured(db, role)` 嚴格排除全域測試 Mock 誤劫持）。
- **向後相容與零痛遷移**：讀取 `role_worker_*` 與 `role_embedding_*` 時，若新鍵尚未設定，自動平滑回退讀取舊鍵（`worker_provider_id`、`embedding_provider_id`、`embedding_model`）；更新新鍵時同步維持舊鍵相容，確保既有測試與升級用戶零斷線。

### 2.3 Firefly III 雙軌保護、多幣別、標籤、兩階段確認、已入帳修改與月度序列（`finance/`）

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
- **M15B-1 新增 `daily_series`**：`GET /api/v1/finance/summary` 利用既有當月支出查詢順手回傳本月 `1 日` 至月底之每日開銷、累計開銷（未來日為 `null`）與交易筆數，零額外 Firefly 請求。

### 2.4 Agent 短期記憶滑動視窗、多人格對話隔離、交接背景、L4 雙軌做夢與安全遺忘

- **短期記憶防回音鐵律（M11.1 / M13A / M13A.1 / M14B / M15D-1）**：`agent/history.py` 以 `ORDER BY id DESC LIMIT 40` 取得最新訊息反轉正序，並透過 `history_sanitize.py` 成對修復殘缺 `tool_calls` 與修剪開頭孤兒 `tool`；**僅對 `role == "user"` 訊息加上當地 `[MM/DD HH:MM]` 前綴**（禁止加在 `assistant` 訊息上），且於輸出端再執行一次防禦性正則剝離（`strip_echoed_timestamps`）；對附有 `message_attachments` 之 `user` 訊息自動附加單行標記（含 `#id`、檔名、分類與摘錄前段）以打通跨輪追問，並寫入 `persona_id`。
- **方案甲按人格獨立今日主串與舊串防串味鎖（M13A $\to$ M15D-1 `agent/daily_rotation.py`）**：
  - 採**當地時區 04:00 換日線**定義「邏輯日」（`logical_date = (local_dt - 4h).date()`），並附 **2 小時靜置保護**（避免熬夜聊到 04:05 被腰斬）。
  - **雙觸發自動封存**：① Docker / 後端啟動時（`lifespan.py`）自動將屬於「前一個邏輯日且距最後發言 $\ge 2$ 小時」的未封存主對話標記 `is_archived = 1`（不預建空串）；② 收到新訊息時（`daily_rotation.py`）惰性檢查是否跨日封存並建立今日主串。
  - **按 `persona_id` 獨立持有（取代舊版全站單一共享主串）**：每個啟用中的 `persona_id` 各自持有當邏輯日最多 1 條未封存主串（`channel = 'main'`, `is_archived = 0`, 標題 `YYYY-MM-DD · <人格名>`）。
  - 切換人格 A $\to$ B 時**保留 A 的今日主串不封存**（同日切回 A 無縫續聊，且不誤觸 `BUG-012` 封存會話草稿過濾）；手動 `/new` 或輪替僅封存目標人格主串。
  - **舊會話續聊防串味鎖**：點開歷史舊對話續聊時，若 `conversations.persona_id` 存在且該人格仍在 `personas` 表中，`build_system_prompt` 優先使用該會話綁定的原人格 `SOUL` 與專屬 `relationship_policies`。
- **跨人格夥伴交接背景（M15D-1 `agent/continuity.py`，取代舊版單人格 6 則／900 字規則）**：
  - 當本串訊息數 $< 6$ 時，前情區塊包含兩小節（合計 $\le 1100$ 字）：① 同人格近 48h 最近一串已封存對話（最多 4 則）；② 近 24h 內**另一位人格**（含未封存今日主串）最後最多 4 則對話，標註 `[MM/DD HH:MM 惠惠]: ...` 並附上硬性防串味護欄（禁止模仿前一位夥伴的口癖與自稱）。
- **活人分段氣泡（M13A / M13C 修復 `BUG-013`）**：由 `app_settings["chat_bubble_split_enabled"]`（預設 `"true"`）控制。開啟時 System Prompt 引導 Agent 在日常聊天使用 `|||` 分成 2–4 則自然短氣泡；`bubbles.py` 補上**程式碼塊／清單／表格安全的 `\n\n` 空行段落備援切分**，同時在 `history.py` 對**近 3 則歷史 `assistant` 訊息保留 `|||` 格式**（更早期才轉為換行）避免上下文風格退化。資料庫仍以**單一 `messages` 紀錄**保存，不消耗 40 筆滑動記憶視窗。
- **五層記憶動態注入 ＋ L2 語意混合檢索說話者標記（M11B + M13B-1/2 + M13D.1 + M15D-1）**：
  - 提供 `save_user_preference` 與 `delete_user_preference` 工具，及前端「L1 畫像」面板行內編輯與刪除；支援 FTS5 + 向量 RRF（$k = 60$）混合召回與可開關自動語意召回 Top-3。
  - System Prompt 精簡注入五層記憶結構：① 活躍 L1 `user_profile_facts`（僅載入 `status='active'`，層 A 共用）；② 最新 `memory_brief`（近 14 天客觀生活脈絡簡報，$\le 600$ 字，層 A 共用）；③ 活躍 `relationship_policies`（「該怎麼對待你」最多 8 條原則，**層 B 嚴格按 `persona_id` 過濾**）；④ 近期相關 `people_entities`（精簡人物關係摘要，上限 10 筆，層 A 共用）。
  - `hybrid_search.py` 透過 1 條批次 `LEFT JOIN personas` 補上 `Chat · 與 <人格名> 的對話`（舊 `persona_id IS NULL` 維持 `Chat` 零破壞），`_keyword_search_messages` 同步支援依人格名搜尋。
- **L4 雙軌做夢（M15D-1 `memory_consolidation/dreamer.py` ＋ `dreamer_policies.py` ＋ `policy_store.py`）**：
  - 維持單一全域 `consolidation_watermark_msg_id`（全部軌道完成後才推進）。
  - **軌道 A（層 A 客觀共用，1 次 Worker LLM）**：不注入任何單一人格 `SOUL` / `policies`，對話標註 `assistant(人格名)`，嚴格以客觀中性第三人稱更新 `facts`、`people` 與 `brief_md`（維持 `CONSOLIDATION_LOCK`、4h 冷卻、快慢雙通道與 `user_explicit` 保護）。
  - **軌道 B（層 B 獨立策略覆盤）**：僅對本輪有新對話或未處理 `interaction_signals` 的 `persona_id` 分別執行輕量呼叫（無活動人格 0 次呼叫），只看該人格自己的 `SOUL`、對話、訊號與既有策略，8 條活躍上限與 5 條 `paused` GC 全程以 `WHERE persona_id = ?` 隔離。
- **安全遺忘管線（M13B-2 / M13D.1 / M14B Gate 2 / M15D-1）**：兩階段安全遺忘管線（`agent/forget_service.py` + `agent/tombstones.py`）先唯讀盤點、經明確確認後鎖定 `CONSOLIDATION_LOCK` 僅依 ID 清理、寫入不可逆 SHA-256 墓碑防寫回（覆蓋做夢、向量重建與混合檢索）並驗證 FTS5/向量索引已刷新，且**維持跨所有人格全域清理**。

### 2.5 九大工具域切分表（28 顆工具，M14B ＋ M15C-Iki-3 `agent/tool_selector.py`）

全系統 28 顆工具依職責劃分為 **9 大工具域**（支援多選陣列 `list[ToolDomain]`，並強制先套用 `feature_diary_enabled` / `feature_habits_enabled` 模組開關之 Schema ＋ Dispatcher 雙重過濾）：

| 工具域 (`ToolDomain`) | 包含工具 | 備註 |
| :--- | :--- | :--- |
| `finance` | `get_finance_options`, `propose_transaction`, `confirm_transaction`, `cancel_transaction_draft`, `query_finance`, `list_recent_transactions`, `update_transaction` | 未命中此域時，連帶略過 `build_firefly_context_block` 外部 HTTP 請求 |
| `schedule` | `create_schedule`, `list_schedules`, `update_schedule`, `complete_schedule`, `delete_schedule`, `start_pomodoro`, `get_pomodoro_status` | 含排程與番茄鐘 |
| `habit` | `create_habit`, `list_habits`, `log_habit` | 受 `feature_habits_enabled` 控制（Schema ＋ Dispatcher 雙重過濾） |
| `attachment` | `pin_attachment`, `list_attachments`, **`send_attachment`** *(M15C-Iki-3)* | 搭配 M14A 6 類 `file_category` 進行釘選、分類檢索與夥伴主動回傳圖片／PDF |
| `forget` | `plan_forget_memory`, `execute_forget_plan` | 搭配 Gate 2 同輪禁偷跑 ＋ Decision $\ge 0.90$ 客觀確認鎖 |
| `diary` | `write_diary`, `search_diary` | 受 `feature_diary_enabled` 控制（Schema ＋ Dispatcher 雙重過濾） |
| `profile` | `save_user_preference`, `delete_user_preference` | **`save_user_preference` 永遠常駐**（約 ~160 tokens），防閒聊漏記偏好 |
| `notification` | `acknowledge_notification` | 對話自然核銷近 6 小時通知 |
| `memory_search` | `search_memory` | 主動關鍵字／混合檢索歷史對話與日記 |

### 2.6 多模態附件分類標準（M14A，`file_category`，6 類標準枚舉）

所有上傳至 `message_attachments` 的圖片與 PDF 一律標記單一標準化分類碼（ASCII 枚舉，Decision 決策模型可直接以 `choice` 與 SQL 索引精準檢索）：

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

*(註：高頻 15 秒一次的宿主機在席心跳存於記憶體 `PresenceTracker`，**不每 15 秒寫入 SQLite**；M14B / M14B.1 的行程裁決快取（含 10 分鐘失敗冷卻負快取）與最近 20 筆除錯追蹤亦存於記憶體環形緩衝，**零新增資料表**，避免無謂 SSD 寫入放大與遷移風險。)*

### 3.1 核心資料表（Phase 1 – M15D-1）

| 資料表 | 用途 | 關鍵欄位（含 M15C-Iki-3 與 M15D-1 增量） |
| :--- | :--- | :--- |
| `app_settings` | 系統與全域設定（含功能模組開關：`feature_habits_enabled`、`feature_proactive_enabled`、`feature_reviews_enabled`、`feature_diary_enabled`；主動陪伴與 Worker 設定、`proactive_desk_whitelist_keywords`；Discord 設定；Google OAuth 與雙向同步設定；M11B 語意記憶設定：`semantic_memory_enabled`、`semantic_auto_recall_enabled`、`semantic_auto_recall_top_k`、`semantic_auto_recall_min_score`、`embedding_source_mode`、`embedding_provider_id`、`embedding_model`、`embedding_custom_base_url`、`embedding_custom_api_key`（加密）、`semantic_last_indexed_at`、`semantic_last_error`；M13A `chat_bubble_split_enabled`；M13B-1 `consolidation_enabled`、`consolidation_last_run_at`、`consolidation_watermark_msg_id`、`consolidation_cooldown_hours`、`consolidation_min_new_messages`、`consolidation_auto_digest_enabled`（預設 `"false"`）；M13C 微休息與在席設定鍵：`break_engine_enabled`、`presence_host_enabled`、`break_micro_interval_min` (預設 `20`)、`break_micro_duration_sec` (預設 `20`)、`break_long_interval_min` (預設 `60`)、`break_long_duration_sec` (預設 `300`)、`break_idle_pause_sec` (預設 `120`)、`break_idle_reset_sec` (預設 `300`)、`break_snooze_min` (預設 `5`)、`break_pause_during_fullscreen` (預設 `"false"`)、`break_pause_during_pomodoro` (預設 `"false"`)、`break_pause_during_away_schedule` (預設 `"true"`)、`break_notify_discord` (預設 `"false"`)；M13D 統一五角色模型分配鍵：`role_worker_provider_id`、`role_worker_model`、`role_embedding_provider_id`、`role_embedding_model`、`role_vision_provider_id`、`role_vision_model`、`role_decision_provider_id`、`role_decision_model`；M14A 附件保留設定：`attachment_retention_days` (預設 `"30"`)、`attachment_auto_cleanup_enabled` (預設 `"true"`)；M14B / M14B.1 / M15C-Iki-2 **Decision 四閘門與雙協議鍵：`decision_turn_router_enabled` (預設 `"true"`)、`decision_forget_gate_enabled` (預設 `"true"`)、`decision_schedule_guard_enabled` (預設 `"true"`)、`decision_avatar_director_enabled`、`decision_api_protocol` (`auto`\|`systemone`\|`chat_json`)、`decision_avatar_capabilities_json`**；以及遷移標記鍵 **`migration_removed_default_hydration_rule`**） | `key` (PK), `value` (TEXT), `is_secret` (BOOL, 加密存放), `updated_at` |
| `llm_providers` | 命名 LLM 供應商連線池設定檔 | `id` (PK), `name` (UNIQUE), `provider_mode`, `base_url`, `api_key_encrypted`, `default_model`, `cached_models_json`, `is_active`, `created_at`, `updated_at` |
| `personas` *(M15D-1 擴充)* | 多人格 Markdown 人設與選配外觀綁定 | `id` (PK), `name`, `content_md`, `is_active`, **`avatar_pack_id` (TEXT NULL)**, `updated_at` |
| `conversations` *(M15D-1 擴充)* | 對話執行緒（方案甲按人格隔離今日主串；保留 `web`/`discord`/`cubic` 舊資料相容） | `id` (PK), `title`, `channel` (`main`/`web`/`discord`/`cubic`), **`persona_id` (INTEGER NULL)**, `is_archived` (INT DEFAULT 0), `created_at`, `updated_at`<br>索引：`idx_conversations_channel_persona(channel, persona_id, is_archived)` |
| `messages` | 對話訊息與工具紀錄（每輪回覆維持 1 筆，不受分段氣泡膨脹影響） | `id` (PK), `conversation_id` (FK), `role`, `content`, `tool_calls_json`, `created_at` |
| `messages_fts` | **FTS5 全文檢索虛擬表** | 以 Trigger 與 `messages.content` 同步（`trigram` tokenizer；1–2 字 CJK 自動降級 `LIKE`） |
| `message_attachments` *(M14A)* | 圖片與 PDF 附件中繼資料、文字摘錄、6 類分類與 30 天保留治理（**絕不存檔案二進位**） | `id` (PK), `conversation_id` (FK NULL), `message_id` (FK NULL), `filename` (TEXT), `mime_type` (TEXT), `kind` (`'image'\|'pdf'`), `file_category` (TEXT DEFAULT `'other'`), `file_size` (INT), `storage_path` (TEXT), `batch_group_id` (TEXT NULL), `chunk_index` (INT NULL), `chunk_total` (INT NULL), `page_range` (TEXT NULL), `extracted_text` (TEXT NULL), `is_pinned` (INT DEFAULT 0), `pin_reason` (TEXT NULL), `expires_at` (TEXT NOT NULL), `file_deleted_at` (TEXT NULL), `created_at` (TEXT NOT NULL)<br>索引：`idx_attachments_conv_msg(conversation_id, message_id)`、`idx_attachments_cat_pin_exp(file_category, is_pinned, expires_at)`、`idx_attachments_batch(batch_group_id)` |
| `message_attachment_refs` *(M15C-Iki-3)* | 夥伴透過 `send_attachment` 回傳既有附件的關聯表（不覆蓋原上傳歸屬） | `id` (PK), `message_id`, `attachment_id`, `created_at`, `UNIQUE(message_id, attachment_id)`<br>索引：`idx_msg_att_refs_msg(message_id)` |
| `user_profile_facts` | **層 A（共用）**：第 1 層核心事實、偏好、承諾與界限 | `id` (PK), `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id` (NULLABLE), `updated_at`, `fact_type` (`fact`\|`preference`\|`commitment`\|`boundary`, DEFAULT `'fact'`), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'user_explicit'`), `confidence` (REAL DEFAULT 1.0), `status` (`active`\|`superseded`\|`expired`, DEFAULT `'active'`), `evidence_quote` (TEXT NULL), `expires_at` (TEXT NULL) |
| `diary_entries` | **層 A（共用）**：第 2 層手寫日記、自動日誌與獨立頁邊批註 | `id` (PK), `entry_date`, `title`, `mood`, `content`, `tags_json`, `source` (`web`\|`discord`\|`agent`\|`auto_digest`), `created_at`, `updated_at`, `agent_feedback` (TEXT NULL), `feedback_updated_at` (TEXT NULL) |
| `diary_fts` | **層 A（共用）**：日記 FTS5 全文檢索虛擬表 | 以 Trigger 與 `diary_entries(title, content)` 同步（1–2 字 CJK 自動降級 `LIKE`） |
| `memory_briefs` | **層 A（共用）**：第 3 層近 14 天客觀生活脈絡簡報 | `id` (PK), `brief_md` (TEXT), `watermark_message_id` (INT), `signals_processed` (INT DEFAULT 0), `created_at` (TEXT) |
| `people_entities` | **層 A（共用）**：第 4 層人物與關係檔案 | `id` (PK), `name` (TEXT UNIQUE), `aliases_json` (TEXT DEFAULT `'[]'`), `relationship` (TEXT DEFAULT `''`), `summary` (TEXT DEFAULT `''`), `notes` (TEXT DEFAULT `''`), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'auto_inferred'`), `updated_at` (TEXT) |
| `relationship_policies` *(M15D-1 重建)* | **層 B（按人格隔離）**：第 5 層做夢產物「該怎麼對待你」相處策略 | `id` (PK), **`persona_id` (INTEGER NOT NULL DEFAULT 1，無硬性 SQL FK 以兼容既有空表裸 SQL 測試)**, `policy_key` (TEXT), `category` (`banter`\|`warmth`\|`style`\|`boundary`), `instruction` (TEXT), `source` (`user_explicit`\|`auto_inferred`, DEFAULT `'auto_inferred'`), `confidence` (REAL DEFAULT 0.7), `active` (INT DEFAULT 1), `updated_at` (TEXT), **`UNIQUE(persona_id, policy_key)`**<br>索引：`idx_rel_policies_persona_active(persona_id, active)` |
| `interaction_signals` *(M15D-1 擴充)* | **層 B（按人格歸屬）**：Discord Reaction 等隱式反饋與交互元資料 | `id` (PK), `signal_type` (`discord_reaction`\|`reply_latency`\|`notification_ack`), `message_id` (INT NULL), `discord_message_id` (TEXT NULL), **`persona_id` (INTEGER NULL)**, `signal_value` (TEXT), `context_snippet` (TEXT DEFAULT `''`), `processed` (INT DEFAULT 0), `created_at` (TEXT)<br>索引：`idx_signals_persona_processed(persona_id, processed, created_at)`（舊 `idx_signals_processed_created` 已升級） |
| `forgotten_tombstones` / `forget_plans` | **全域隱私防護（跨所有人格生效）**：不可逆雜湊防寫回墓碑與兩階段遺忘計畫（M13B-2 / M13D.1） | 儲存不可逆 SHA-256 雜湊與兩階段唯讀盤點暫存計畫（零敏感原文，定義於 `core/schema_ddl_memory.py`） |
| `schedule_items` | 排程、待辦、提醒與時間線事件（與 Google Calendar & Tasks 雙向同步） | `id` (PK), `kind` (`schedule`/`todo`/`reminder`), `title`, `description`, `category`, `start_at`, `end_at`, `status` (`pending`/`done`/`cancelled`), `remind_at`, `max_delay_hours`, `notified_at`, `created_at` |
| `pomodoro_sessions` | 番茄鐘紀錄（同步寫入時間線） | `id` (PK), `task_title`, `duration_sec`, `elapsed_sec`, `status`, `started_at`, `ended_at` |
| `transaction_drafts` | 記帳待確認草稿（HITL，Web 與 Discord 共用） | `id` (PK), `conversation_id` (NULLABLE), `title`, `amount`, `currency`, `tx_type`, `source_name`, `destination_name`, `category`, `tags_json`, `tx_date`, `status`, `firefly_tx_id`, `created_at`, `updated_at` |
| `habits` | 習慣追蹤定義（支援每日與每週彈性目標及截止日） | `id` (PK), `name` (UNIQUE), `icon`, `color`, `unit`, `target_per_day` (INT DEFAULT 1), `frequency_type` (`daily`\|`weekly`, DEFAULT `'daily'`), `target_per_week` (INT NULL), `end_date` (`YYYY-MM-DD` NULL), `archived` (INT DEFAULT 0), `created_at` |
| `habit_logs` | 每日習慣打卡紀錄 | `id` (PK), `habit_id` (FK → `habits.id` ON DELETE CASCADE), `log_date` (`YYYY-MM-DD`, 當地時區), `count`, `note`, `created_at` |
| `proactive_rules` | 人設主動陪伴與定期回顧規則（**已預設移除重複的 90 分鐘喝水規則**，由 `migration_removed_default_hydration_rule` 記錄遷移） | `id` (PK), `name`, `rule_type`, `trigger_type`, `interval_minutes`, `time_of_day`, `day_of_week`, `day_of_month`, `cron_expr`, `prompt_hint`, `enabled`, `last_triggered_at`, `created_at`, `updated_at`, `desk_only` (INTEGER NOT NULL DEFAULT 0) |
| `external_sync_links` | 外部日曆與任務雙向映射表 | `id` (PK), `entity_type` (`schedule_item`/`habit`), `local_item_id`, `provider` (`google_calendar`/`google_tasks`), `external_id`, `external_etag`, `last_synced_at`, `UNIQUE(entity_type, local_item_id, provider)` + `idx_ext_sync_provider_ext_id` |
| `monthly_reports` | 月度自動總結報表快照 | `id` (PK), `report_month` (`YYYY-MM`, UNIQUE), `metrics_json`, `summary_md`, `generated_at`, `pushed_at` |
| `memory_embeddings` | **L2 語意向量記憶表（支援任意維度與雙引擎檢索）** | `id` (PK), `source_type` (`message`\|`diary`), `source_id` (INT), `conversation_id` (INT NULL), `content_preview` (TEXT), `model_name` (TEXT), `dimensions` (INT), `embedding_blob` (BLOB, packed float32), `created_at` (TEXT), `UNIQUE(source_type, source_id)` + `idx_mem_emb_model_dim(model_name, dimensions)` + `idx_mem_emb_conv(conversation_id)` |
| `notifications` | **獨立通知中心與履約統計表（支援 `source_type='break'`）** | `id` (PK), `source_type` (`proactive`\|`reminder`\|`monthly_report`\|`system`\|**`break`**), `source_id` (INT NULL), `title` (TEXT), `message` (TEXT), `avatar_mood` (TEXT DEFAULT `'happy'`), `status` (`pending`\|`done`\|`dismissed`\|`expired`, DEFAULT `'pending'`), `ack_channel` (TEXT NULL: `web`\|`discord`\|`cubic`\|`system`), `created_at` (TEXT), `expires_at` (TEXT NULL), `responded_at` (TEXT NULL) + `idx_notifications_status_created(status, created_at)` |

---

## 4. API 與 WebSocket 契約規範（Contracts）

### 4.1 REST API 端點總覽（前綴 `/api/v1`）

| 模組 | 方法與路徑 | 功能說明 |
| :--- | :--- | :--- |
| **Health** | `GET /health` | 服務健康狀態、`env`（`development`/`production`）、脫敏 `firefly_target`、Firefly 連線狀態、已連線終端數量 |
| **Settings** | `GET /settings` / `PUT /settings`<br>`POST /settings/test-llm` / `POST /settings/test-firefly` | 讀取（API Key 遮罩）與更新系統設定（含 `feature_diary_enabled`、`chat_bubble_split_enabled`）及連通性測試 |
| **LLM Providers** | `GET/POST /settings/providers` · `PUT/DELETE /settings/providers/{id}` · `POST /settings/providers/{id}/activate`<br>`POST /settings/providers/fetch-models` · `POST /settings/providers/import-litellm-yaml` | 命名供應商連線池 CRUD、切換啟用、`/v1/models` 探測與 LiteLLM YAML 安全匯入 |
| **Model Roles (M13D)** | `GET /settings/model-roles`<br>`PUT /settings/model-roles`<br>`POST /settings/model-roles/{role}/test` | 讀取五角色目前分配與生效摘要、批次更新五角色分配（同步向後相容舊鍵）、針對單一角色（`chat`/`worker`/`embedding`/`vision`/`decision`）即時測試連線（支援未儲存表單覆寫） |
| **Decision *(M14B / M14B.1 / M15C-Iki-2)*** | `GET /decision/config` · `PUT /decision/config`<br>`GET /decision/recent`<br>**`GET /decision/avatar-capabilities` · `PUT /decision/avatar-capabilities`** | 讀取／更新四閘門獨立開關（`turn_router_enabled` / `forget_gate_enabled` / `schedule_guard_enabled` / `avatar_director_enabled`）、`api_protocol`（`auto`/`systemone`/`chat_json`）與角色就緒狀態（`role_configured`、`effective_model`）；查詢最近 20 筆脫敏記憶體決策追蹤（`gate`, `latency_ms`, `outcome`, `fallback`, `timestamp`）；同步目前 `.iki` 角色動態能力清單供 Gate 4 無限擴展 |
| **Attachments *(M14A / M15C-Iki-3.1)*** | `POST /agent/attachments`<br>`GET /agent/attachments`<br>`GET /agent/attachments/{id}/file`<br>`PATCH /agent/attachments/{id}`<br>`DELETE /agent/attachments/{id}`<br>`POST /agent/attachments/cleanup` | Multipart 上傳圖片／PDF（支援 `batch_group_id` / `chunk_index` / `chunk_total` / `page_range`）；依分類／釘選／會話查詢附件清單；回傳原檔預覽（若實體檔已逾 30 天清除則回傳 `410 Gone`）；更新 `is_pinned` / `pin_reason` / `file_category`；刪除單筆附件；立即執行已到期未釘選原檔清理 |
| **Notifications** | `GET /notifications?status=all\|pending\|done\|dismissed\|expired&limit=30`<br>`POST /notifications/{id}/ack`<br>`GET /notifications/stats?days=30` | 查詢獨立通知清單與未處理數、單筆標記 `done`（做了）或 `dismissed`（沒做）並同步清除 Cubic/Toast 與觸發 `NotificationAckedEvent` 聯動核銷待辦、以及 30 天通知履約率統計 |
| **Presence & Breaks (M13C)** | `POST /presence/heartbeat`<br>`GET /presence/status`（含 `host_connected` 與牆鐘即時累計/倒數）· `PUT /presence/config`<br>`POST /presence/break/action`（`done` \| `snooze` \| `skip`）<br>`POST /presence/break/trigger`（開發／手動試跑測試） | 接收宿主機／瀏覽器雙軌獨立槽位在席心跳（60s 內 `host_agent` 嚴格優先）、查詢在席與連續久坐倒數、讀寫微休息與健康優先暫停開關，以及完成／延後／略過當次休息 |
| **Finance *(M15B-1)*** | `GET /finance/options` · `GET /finance/summary?range=today\|month&currency=`（**新增 `daily_series`**）<br>`POST /finance/transactions` · `GET /finance/transactions/recent?limit=10` · `PATCH /finance/transactions/{tx_id}` · `DELETE /finance/transactions/{tx_id}` | 帳戶/幣別/分類/標籤選項、依幣別摘要（零額外請求回傳本月每日／累計支出序列，未來日為 `null`）、手動記帳、近期交易查詢、已入帳交易合併修改與一鍵刪帳 |
| **Finance Drafts** | `GET /finance/drafts?status=pending&conversation_id=` · `POST /finance/drafts`<br>`POST /finance/drafts/{id}/confirm` · `POST /finance/drafts/{id}/cancel` | 指定會話待確認草稿（自動過濾封存/過期草稿）、建立草稿（含幣別繼承、後綴正規化與 `tags`）、確認覆寫寫入 Firefly 或取消 |
| **Agent *(M15C-Iki-2/3 / M15D-1)*** | `POST /agent/chat`（SSE 新增 `event: avatar_cue`、`event: assistant_attachments`；回應附 `bubbles: list[str]`；**`attachment_ids: list[int]` 單輪上限放寬為 10 個混合附件**）<br>`GET /agent/conversations/daily?persona_id=` · `POST /agent/conversations/daily/rotate?persona_id=`<br>`GET /agent/conversations?include_archived=false`（**附 `persona_id`, `persona_name`**）· `GET/PATCH/DELETE /agent/conversations/{id}`<br>`GET/POST /agent/personas` · `PUT/DELETE /agent/personas/{id}`（**含 `avatar_pack_id`**）<br>`GET /agent/memory/profile` · `PATCH/DELETE /agent/memory/profile/{id}`<br>`GET /agent/memory/search?q=&limit=10`（**附 `persona_name`**） | 支援只傳附件不打字、10 檔混傳（圖片 $>4$ 張分批）、Gate 1 前置分流、Gate 4 2.5D 表演導演、夥伴回傳圖片／PDF、分段氣泡、單輪多草稿、滑動視窗、可選自動語意召回、跨人格交接與舊串防串味、五層記憶注入、按人格獨立每日主串輪替、人設 CRUD、L1 畫像管理與 Hybrid 混合檢索 |
| **Semantic Memory** | `GET /agent/memory/semantic/status` · `PUT /agent/memory/semantic/config`<br>`POST /agent/memory/semantic/test` · `POST /agent/memory/semantic/reindex` · `DELETE /agent/memory/semantic/index` | 語意記憶狀態與引擎偵測、設定、探測維度、重建與清空索引 |
| **Memory Consolidation & Forget *(M13B-1/2 / M15D-1)*** | `GET /memory/consolidation/status` · `POST /memory/consolidation/run`（支援 `force=true`）<br>**`GET /memory/consolidation/overview?persona_id=`**<br>**`GET/POST /memory/consolidation/policies?persona_id=` · `PATCH/DELETE /memory/consolidation/policies/{id}`**<br>**`POST /memory/consolidation/cleanup`（支援 `persona_id`）** · **`GET /memory/consolidation/export?persona_id=`**<br>`/memory/consolidation/people` · `/memory/consolidation/forget/{plan,execute}` · `GET /memory/consolidation/tombstones` | L4 雙軌做夢狀態／觸發／總覽、人物檔案 CRUD、相處策略查詢／新增／一鍵去重與備份匯出全面支援按 `persona_id` 隔離（未傳自動對齊當前啟用人格），以及兩階段全域安全遺忘與不可逆墓碑查詢 |
| **Scheduler** | `GET/POST/PATCH/DELETE /scheduler/items`<br>`GET /timeline?view=day\|week\|month&date=YYYY-MM-DD`<br>`POST /scheduler/pomodoro/start\|pause\|resume\|stop` · `GET /scheduler/pomodoro/current` | 排程/待辦/提醒 CRUD（附 `synced_providers`，支援 `emit_event` 與 `ScheduleChangedEvent` 雙向聯動）、時間線聚合與 UTC 牆鐘番茄鐘控制 |
| **Habits** | `GET/POST /habits` · `PATCH/DELETE /habits/{id}`<br>`POST /habits/{id}/log` · `DELETE /habits/logs/{log_id}` · `GET /habits/heatmap?days=365&habit_id=` | 每日與每週彈性習慣 CRUD、打卡/撤銷、Streak 與 365 天熱力圖 |
| **Diary** | `GET /diary?month=YYYY-MM&q=&mood=` · `POST /diary` · `GET/PATCH/DELETE /diary/{id}`<br>`POST /diary/{id}/feedback` | 日記月份列表、關鍵字/心情篩選、完整 CRUD 與獨立人設頁邊批註（不改動原文） |
| **Reports** | `GET /reports/monthly` · `GET /reports/monthly/{month}` · `POST /reports/monthly/{month}/generate` | 歷史月報清單、查詢指定月份報表與即時重算（附帶附件分類統計與待清理詢問清單；鎖定 `persona_id` 防競態） |
| **Proactive** | `GET/PUT /proactive/config`（含 `desk_whitelist_keywords`）<br>`GET/POST /proactive/rules` · `PATCH/DELETE /proactive/rules/{id}`（含 `desk_only`）· `POST /proactive/rules/{id}/trigger` | 主動陪伴全域設定、情境靜默設定、日/週/月陪伴與回顧規則 CRUD 與試跑端點（靜默時回傳具體 `skipped_reason`） |
| **Discord** | `GET /channels/discord/status` · `PUT /channels/discord/config`<br>`POST /channels/discord/start` · `POST /channels/discord/stop` · `POST /channels/discord/test-notify` | Discord Bot 執行狀態、加密設定、免重啟即時開關與測試推播 |
| **Google Sync** | `GET /integrations/google/status` · `PUT /integrations/google/config`<br>`GET /integrations/google/auth-url?redirect_uri=` · `GET /integrations/google/callback`<br>`POST /integrations/google/disconnect` · `POST /integrations/google/sync-now?direction=both\|push\|pull` | Google OAuth 2.0 授權、雙向同步設定與手動即時推送／拉取／雙向同步 |
| **Cubic** | `GET /cubic/status` / `POST /cubic/simulate` | 查看已連線終端（虛擬/實體）並支援手動觸發測試畫面 |

---

### 4.2 Cubic 終端 WebSocket 協議契約（`/ws/cubic`）

> **核心原則**：本協議由 **網頁虛擬模擬器（`VirtualCubic`）** 與 **Phase 2B 實體 HoloCubic（$320 \times 240$, Lua + LVGL）** 100% 共用。  
> **Unicode 截斷鐵律（Milestone 0 審計納入）**：所有字數上限皆以 **Unicode Code Points (`len(str)`)** 計算，並由後端 `cubic_gateway/protocol.py` 在推播前統一強制截斷（超長補 `…`），避免 Lua 原生 `#str` 按 UTF-8 Byte 切破中文字。

#### A. 客戶端連線握手（Client $\to$ Server）

```json
{
  "type": "hello",
  "client_type": "virtual_web",
  "device_id": "web-sim-01",
  "capabilities": ["display", "keys"]
}
```

*(實體硬體上線時 `client_type` 為 `"holocubic_hw"`)*

#### B. 伺服器狀態推播（Server $\to$ Client，五態完整契約）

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

*(硬上限：`title` $\le 16$ 字元，`message` $\le 60$ 字元；`notification_id` 為選填整數，100% 向後相容舊端與實體硬體；**M15C-Iki-2 起 `avatar_mood` 支援由 Gate 4 決策輸出**)*

5. **`BREAK_COMPANION`（護眼喝水與久坐伸展陪做互動，`ttl_sec = 0`，隨倒數更新並於結束後自動歸位）**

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

*(硬上限保護：`title` $\le 16$ 字元、`suggestion` $\le 48$ 字元、`avatar_action` 列舉 `drink_water | look_far | stretch | breathe`。實體與虛擬按鍵語意：短按 `HOME` $\to$ 標記「已完成 (`done`)」並回 `IDLE`；短按 `RIGHT` $\to$ 延後 `snooze_min` 分鐘；短按 `LEFT` $\to$ 略過本次 (`skip`)。)*

#### C. 客戶端按鍵與確認回傳（Client $\to$ Server）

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

- Client 每 `30s` 發送 `{"type": "ping"}`，Server 回覆 `{"type": "pong", "timestamp": ...}`；斷線時 Client 採指數退避重連（1s $\to$ 2s $\to$ 5s $\to$ 最大 15s）。

#### E. 即時同步與防重複彈窗規範

1. **IDLE 時鐘與下一日程自動刷新**：後端 `cubic_gateway/hub.py` 每 10 秒檢查變動並廣播（僅取未來未結束之 `next_event` 與 `notifications` 待處理數），前端 `IdleView.tsx` 補上本地每秒刷新備援。
2. **番茄鐘 1 秒即時倒數同步**：後端 `scheduler/pomodoro.py` 以真實 UTC 牆鐘計算並每 1 秒透過 `EventBus` 發佈 `PomodoroUpdatedEvent`。
3. **瞬態狀態 TTL 後端歸位 ＋ 跨通道回覆／核銷／休息事件聯動**：收到 `NotificationAckedEvent` 或 `UserRepliedEvent` 或超過 `ttl_sec` 即自動將 `AGENT_NOTIFY` 歸位 `IDLE`；收到 `BreakTriggeredEvent` / `BreakUpdatedEvent` / `BreakEndedEvent` 時即時切換、更新倒數與結束 `BREAK_COMPANION`；前端 `useCubicStore` 以 `dismissedNotifyTimestamp` 去重杜絕切頁重複彈窗。
4. **前端全域持久 WebSocket 連線**：掛載於最頂層 `App.tsx`。

---

## 5. 前端架構設計（`frontend/` — Warm Companion 2.5D SPA）

前端採用 **Vite ＋ React 18+ ＋ TypeScript（`strict: true`，零 `any`）＋ Tailwind CSS ＋ Recharts ＋ Zustand ＋ lucide-react ＋ `pdf-lib` ＋ `@ikijs/engine` & `@ikijs/format`（精確版本鎖定＋線上最新版雙軌）**，打包為純靜態 SPA。所有彈出抽屜（`NotificationDrawer`）、自研下拉選單（`WarmSelect`）與編輯彈窗（`MemoryEditModal`）一律使用 React **`createPortal(..., document.body)`** 渲染，徹底避免受到父層 `backdrop-blur` 或 `overflow` 剪裁破版。

### 5.1 視覺系統與核心佈局（M15A – M15C-Iki-3.1 已落地，取代舊版頂部 `Navbar` 設計）

- **暖陽書房 / 暖炭咖啡雙主題**：燕麥米底（`#EFEAE0`）／暖白紙卡（`#FFFDF9`）／暖陶橘（`#D97757`）／鼠尾草綠（`#4F8A6E`），對應深暖炭（`#151311`）／深暖咖啡卡（`#211E1B`）。
- **無界佈局與互動背景**：全站移除頂部橫條，改為無垂直分隔線可收合左側邊欄 `Sidebar.tsx`（頂部 Brand $\to$ 總覽 $\to$ 時間線 $\to$ 習慣 $\to$ 留白 $\to$ 設定 $\to$ 最底部夥伴停靠框＋`z-40` 搖晃通知鈴鐺）；底層為純 MIT `<canvas>` 水彩光暈與點擊擴散圓點波 `AmbientDotWave.tsx`；全站卡片統一為方案 3 `WarmInteractiveCard.tsx`（柔霧暖虛框＋懸停邊緣深影微浮＋不干擾輸入框的跨層點擊漣漪）；全站下拉選單統一為 Portal 自研 `WarmSelect.tsx`；全域 6px 透明軌道無箭頭細捲軸與去數字框 spinner。
- **2.5D `zeikar/iki` 單實例浮動圓形頭像舞台**：
  - `vite-plugins/avatarCatalog.ts` 只掃描 `public/assets/avatar/{official,custom}/` 內之 `.iki` 檔與選配 `.meta.json`，動態抽出 `expressions` / `motions` / `loops` / `ParamFx*` 寫入 `catalog.json` 並自動同步至後端 Gate 4。
  - 全站只掛載單一 `FloatingCompanionStage.tsx`：平時停靠側邊欄 `46px` 圓框，進入對話頁自動平滑飛移放大為 `88px` 正圓浮動跨在聊天卡左邊界接縫上；內建 `player.setView(...)` 頭肩特寫裁切、`PomodoroAvatarRing.tsx` 極細鼠尾草綠番茄鐘減少進度環（懸停顯示即時倒數）與 `AvatarFxOverlay.tsx` 外圍粒子。
- **總覽、對話與設定頁精修**：
  - **總覽頁**：100% 單屏 Bento（`8:4` 比例），左主卡支援持久化 `[每日 | 累計 | 分類]` 切換（分類採橫向柱狀圖，取代舊版圓餅圖），右上方由 HoloCubic 擔任首屏大時鐘，下方快速記帳／近期交易／待辦清單採整框點擊彈窗修改與刪除。
  - **對話頁**：左右兩欄（歷史會話／日記 ＋ 記憶／做夢／人設）皆可獨立收合並持久化進入純淨置中對話模式；支援夥伴回傳圖片／PDF 顯示、10 附件混傳計數防呆與後端友善錯誤透傳。
  - **設定頁**：極簡標題「系統設定」，收斂為「外觀與外部設定」與「AI 供應商連線設定（點 5 顆模型大框展開對應功能）」兩大折疊卡片，內建雙語 `GuideDocModal.tsx`（含 `docs/guides/images/` 圖片打包與 `[繁體中文 | English]` 切換）與 2.5D 夥伴工作室。

### 5.2 目錄結構（保留完整檔案對照，含 M15D-2 預定減壓與升級元件）

```text
frontend/
├── vite-plugins/
│   ├── avatarCatalog.ts            # (M15C-Iki-1) 自動掃描 official/ 與 custom/ 的 .iki 模型與能力清單並同步 catalog.json
│   └── guideDocs.ts                # (M15B) 打包 docs/guides/{zh-TW,en,images} 供前端離線彈窗閱讀
└── src/
    ├── main.tsx
    ├── App.tsx                     # 路由、全域版面（無頂部橫條）、頂層 /ws/cubic 持久連線、環境模式同步與主動陪伴浮動 Toast
    ├── api/
    │   ├── client.ts               # 統一 fetch / 錯誤攔截 / BaseURL 封裝
    │   ├── agent.ts                # 對話 SSE 串流、按人格每日主串輪替、會話管理、人設 CRUD、L1 記憶與 Hybrid 檢索 API
    │   ├── agentStream.ts          # (M15D-2 預定) 從 agent.ts 抽出之 SSE 串流解析輔助
    │   ├── attachments.ts          # (M14A) /api/v1/agent/attachments/* 封裝與檔案預覽 URL
    │   ├── avatarAssets.ts         # (M15C-Iki-1) .iki 目錄與資源讀取
    │   ├── ikiRuntime.ts           # (M15C-Iki-1) 精確鎖定版與 esm.sh 最新版雙軌載入器
    │   ├── decision.ts             # (M14B / M15C-Iki-2) /api/v1/decision/{config,recent,avatar-capabilities} 封裝
    │   ├── consolidation.ts        # /api/v1/memory/consolidation/* 做夢狀態、觸發、按人格隔離實體 CRUD、匯出與全域安全遺忘 API
    │   ├── semanticMemory.ts       # 語意記憶狀態、設定、測試維度、補建/重建與清空索引 API
    │   ├── finance.ts              # 記帳、帳戶/幣別/分類/標籤選項、daily_series、近期交易修改/刪除與會話隔離草稿 API
    │   ├── scheduler.ts            # 排程、時間線（含 synced_providers 與 is_all_day）與番茄鐘 API
    │   ├── habits.ts               # 習慣 CRUD（含每日/每週目標與 end_date）、打卡與熱力圖 API
    │   ├── diary.ts                # 日記清單、篩選、CRUD 與 requestDiaryFeedback(id) 頁邊批註 API
    │   ├── reports.ts              # 月度報表查詢與即時產生 API
    │   ├── proactive.ts            # 主動陪伴設定（含 desk_whitelist_keywords）、規則 CRUD（含 desk_only）與立即試跑 API
    │   ├── presence.ts             # (M13C) /api/v1/presence/* 封裝（含瀏覽器備援心跳）
    │   ├── notifications.ts        # /api/v1/notifications/* 通知清單、核銷與履約統計 API
    │   ├── discord.ts              # Discord Bot 狀態、設定、即時啟停與測試推播 API
    │   ├── google.ts               # Google OAuth 授權、雙向開關、拉取間隔與立即雙向同步 API
    │   ├── settings.ts             # 全域設定、功能模組開關、命名 LLM 供應商 API
    │   ├── modelRoles.ts           # (M13D) /api/v1/settings/model-roles/* 封裝
    │   ├── guides.ts               # (M15B) 離線雙語教學文件 API
    │   └── cubicWs.ts              # /ws/cubic WebSocket Client（含指數退避重連與 30s 心跳）
    ├── hooks/
    │   └── useActivePomodoro.ts    # 即時番茄鐘進度環與倒數 Hook
    ├── utils/
    │   └── pdfSplitter.ts          # (M14A) 使用輕量 pdf-lib 於瀏覽器端拆解大型 PDF（>15MB 或 >20頁）為每批 10 頁安全分片（上限 10 批）
    ├── stores/
    │   ├── useAppStore.ts          # 系統設定狀態、主題、appEnv (DEV/PROD) 與功能模組開關狀態
    │   ├── useThemeStore.ts        # (M15A) 暖陽書房 / 暖炭咖啡雙主題切換
    │   ├── useCubicStore.ts        # 虛擬終端即時狀態（五態）、全域連線狀態、TTL 倒數與 dismissedNotifyTimestamp 去重
    │   └── useAvatarStore.ts       # (M15C-Iki-1/2) 2.5D 表演、外觀切換與 Gate 4 能力同步
    ├── components/
    │   ├── common/                 # WarmInteractiveCard, WarmSelect, SimpleMarkdown, warmChartTheme, CompanionAvatar, IkiAvatarCanvas (299L 鎖死不動), AvatarFxOverlay, PomodoroAvatarRing
    │   ├── layout/                 # AmbientDotWave, Sidebar, SidebarTooltip, CompanionAvatarButton, FloatingCompanionStage, NotificationDrawer (createPortal), StatusBadges, ProactiveToast（舊版 Navbar 已於 M15A 移除）
    │   ├── dashboard/              # FinanceOverviewCard, FinanceChartView（橫向分類柱狀圖取代舊 CategoryDonutCard）, QuickExpenseForm（含標籤選取能力）, RecentTransactionsCard, DashboardTodoCard, TransactionEditModal, TodoEditModal
    │   ├── agent/
    │   │   ├── AttachmentTray.tsx      # 獨立附件預覽條（縮圖／PDF 批次進度／移除鈕／📎 選檔，支援 10 檔混傳防呆）
    │   │   ├── ChatMessageBubble.tsx   # 支援 ||| 分段氣泡、使用者附圖／PDF 膠囊、分類徽章、一鍵 📌 釘選保護與夥伴回傳附件顯示
    │   │   ├── AgentChatArea.tsx / AgentDiarySection.tsx / ConversationSidebar.tsx / AgentChatInput.tsx / DraftConfirmCard.tsx / AgentMemoryPanel.tsx / ProfileFactCard.tsx
    │   │   └── PersonaEditorModal.tsx  # (+ M15D-2 預定 PersonaAvatarBindField / usePersonaSwitch)
    │   ├── memory/                 # MemoryDreamingPanel (+ M15D-2 MemoryCleanupBox), MemoryEntitiesSection (M15D-2 按當前人格顯示), MemoryPeopleList, MemoryEditModal (createPortal 多行編輯)
    │   ├── diary/                  # DiarySidebar, DiaryWorkspace (顯示「自動日誌」徽章與獨立「夥伴批註反饋」框及「請夥伴看看」鈕)
    │   ├── timeline/               # TimelineCharts, TimelineTodoList (過濾 todo/reminder + Google 同步徽章)
    │   ├── reports/                # MonthlyReportView, ReportMetricsCards
    │   ├── habits/                 # HabitHeatmap, HabitCard, HabitFormModal
    │   ├── settings/
    │   │   ├── SettingsAppearanceBar.tsx / SettingsAccordionItem.tsx / DismissibleNoticeBanner.tsx
    │   │   ├── AvatarPreviewPanel.tsx / AvatarStudioControls.tsx
    │   │   ├── GeneralFireflyPanel.tsx / GuideDocModal.tsx
    │   │   ├── LlmProviderPanel.tsx        # 供應商連線池（Base URL、API Key 與完整 /v1/models 探測清單）
    │   │   ├── ModelRoleAssignmentCard.tsx # 五角色模型路由分配表（點擊展開對應功能）
    │   │   ├── DecisionGatePanel.tsx       # 四閘門獨立開關 ＋ api_protocol 切換 ＋ 折疊式最近 20 筆脫敏追蹤
    │   │   ├── FeatureModulesPanel.tsx
    │   │   ├── BreakPresencePanel.tsx      # 20-20-20 微休息設定、健康優先暫停開關與隱私警示
    │   │   ├── ProactiveCompanionPanel.tsx # 唯讀「目前背景模型」標籤與跳轉錨點
    │   │   ├── SemanticMemoryPanel.tsx     # 語意開關、自動召回與索引操作＋唯讀「目前 Embedding 模型」標籤
    │   │   ├── DiscordChannelPanel.tsx
    │   │   ├── GoogleSyncPanel.tsx / GoogleSyncConfigFields.tsx / GoogleSyncActions.tsx
    │   │   └── CubicSimulatorCard.tsx      # (M15A 起已由 Dashboard 右上 HoloCubic 大時鐘擔任主展示)
    │   └── virtual-cubic/          # 68x46mm (aspect-[68/46]) 虛擬 HoloCubic 模擬器（首屏大時鐘）
    │       ├── VirtualCubicFrame.tsx   # 外框 + 5 顆模擬實體鍵 (L/R/U/D/HOME)
    │       ├── IdleView.tsx            # 待機時鐘（含本地即時同步）與下一行程
    │       ├── FinancePopupView.tsx    # 今日花費、剩餘預算、4 分類圓餅圖
    │       ├── PomodoroView.tsx        # 任務與即時倒數進度條
    │       ├── AgentNotifyView.tsx     # 提醒與對話氣泡
    │       └── BreakCompanionView.tsx  # 角色喝水/眺望/伸展動態陪做畫面 ＋ 倒數進度條 ＋ 完成/延後/略過提示
    └── pages/
        ├── DashboardPage.tsx       # 100% 單屏 Bento (8:4)：左主卡 [每日|累計|分類] + 右 HoloCubic 時鐘 + 快速記帳/近期交易/待辦彈窗編輯
        ├── AgentPage.tsx           # 左右兩欄獨立收合持久化、對話/日記切換、10 附件混傳拖曳與 Ctrl+V 貼圖（M15D-2 預定減壓拆分）
        ├── TimelinePage.tsx        # 「時間線與番茄鐘 / 月度總結報表」子分頁切換
        ├── HabitsPage.tsx          # 每日與每週彈性習慣分組統計、打卡卡片與 52 週 GitHub 熱力圖
        └── SettingsPage.tsx        # 極簡標題「系統設定」，收斂為「外觀與外部設定」與「AI 供應商連線設定」兩大折疊卡片
```

> **架構低耦合原則**：PDF 拆檔邏輯與 API 呼叫抽離至 `utils/pdfSplitter.ts` 與 `api/attachments.ts`，`DecisionGatePanel.tsx` 保持獨立元件避免膨脹 `SettingsPage.tsx`；`IkiAvatarCanvas.tsx` 鎖定 `299` 行不動；M15D-2 亦針對 `PersonaEditorModal`、`MemoryDreamingPanel`、`AgentPage` 與 `api/agent.ts` 進行減壓拆分。

### 5.3 多語系（i18n）輕量策略（防 Token 浪費原則）

- **不自製 `scan_i18n.py` 掃描腳本**。
- **前後端職責分離**：後端 API 欄位與錯誤碼維持英文、使用者資料支援 UTF-8；前端待後續排程定型後於 M16 導入 `react-i18next`（邁向 `v1.0.0`）。

---

## 6. 基礎設施與部署架構（`infra/`）

### 6.1 兩種 Compose 檔案的明確分工、輕重選配套件與一鍵啟動器

1. **`infra/docker-compose.dev.yml`（開發期專用）**：
   - 僅啟動隔離的 `wasat-firefly-dev`（對映本機 Port **`18080`**）與獨立資料庫 `wasat-firefly-dev-db`（Volume: `wasat_dev_firefly_db`）。
   - **完全不碰宿主機原本運行的 `firefly-iii` 容器與資料卷**。
   - 後端直接於 Conda 環境啟動熱重載：`conda activate wasat` $\to$ `uvicorn app.main:app --app-dir backend --reload --port 8000`；前端使用 `pnpm dev`。
2. **`infra/docker-compose.yml`（正式自用與開源發佈，v0.9.0+）**：
   - **輕重分離（方案 A）**：核心 `requirements.txt` 維持輕量開箱即用（含 `discord.py`、`httpx`、純 Python 餘弦向量檢索備援，以及 `Pillow`、`pypdf`、`python-multipart`）；進階選配（`litellm`、`sqlite-vec>=0.1.6`）隔離於 `requirements-optional.txt` 並由 `INSTALL_OPTIONAL: ${INSTALL_OPTIONAL:-false}` 控制（預設維持輕量；需要時於 `.env` 設 `INSTALL_OPTIONAL=true` 後重建即可）。
   - 預設啟動 `wasat-backend`（僅對容器內網 `expose: ["8000"]`，不佔用宿主機 Port `8000`；掛載 `../data:/app/data`（同時承接 `data/attachments/YYYY-MM/`）與 `../.env:/app/.env:ro`）與 `wasat-frontend`（Port `3000` / Nginx 反向代理 `/api` 與 `/ws` 至後端）。
   - **`infra/nginx.conf`**：於 `server` 區塊設定 **`client_max_body_size 20M;`**（避免正式版 Docker 上傳超過 1 MB 手機照片或 PDF 分片時噴 HTTP 413）、開啟 **`gzip` 壓縮 `.iki` JSON**、對 **`/assets/avatar/catalog.json` 與 `manifest.json` 設 `Cache-Control: no-cache`**、`/api/` 關閉緩衝支援 SSE、`/ws/` 支援 WebSocket Upgrade。
   - **`Dockerfile.frontend`**：同步納入 **`docs/guides/`** 供離線設定教學彈窗閱讀，且 **`.dockerignore` 絕不排除 `frontend/public/assets/avatar/custom/`** 讓個人 `.iki` 角色能打包進本地正式 Docker。
   - 透過 `extra_hosts: ["host.docker.internal:host-gateway"]` 確保容器內的後端可直接連線至宿主機既有的 Firefly III、本機 Ollama 或 LiteLLM Proxy。
   - 透過 `profiles: ["with-firefly"]` 選配啟動內建 Firefly III。
3. **宿主機在席代理（M13C，選配）與 Windows 零終端啟動器（M15B-3）**：
   - 宿主機可選執行 `python tools/presence_agent.py`（或 Windows 無視窗 `pythonw tools/presence_agent.py`）連入本機 `http://127.0.0.1:3000` 回報在席與全螢幕狀態。
   - 根目錄提供 `start-wasat.bat`（雙擊一鍵啟動 Docker ＋ 背景無黑窗 `presence_agent.py` ＋ 自動開網頁）、`stop-wasat.bat`（一鍵停止 `presence_agent.py` 與 Docker 容器）與 `tools/setup-presence-autostart.bat`（Windows 開機自動啟動捷徑設定器）。

### 6.2 跨平台路徑、忽略清單與環境變數規範

- Python 一律使用 `pathlib.Path`，嚴禁硬編碼反斜線 `\` 或磁碟機代號（如 `C:\`）。
- **`.gitignore` 與 `.dockerignore` 錨定規則**：永久隔離 `.env`、`*.key`、`*.pem`、`mykey.py`、`data/*.db*`、`data/attachments/`，嚴格錨定 `/USER.md`、`/DREAMS.md`、`/memory/`（防止誤忽略 `frontend/src/components/memory/` 原始碼），並於 `.gitignore` 隔離 **`frontend/public/assets/avatar/custom/*`**（保留 `official/` 進 Git；`.dockerignore` 絕不排除 `custom/` 以保留本地打包），皆受 `backend/tests/test_repo_ignore_rules.py` 每次 `pytest` 強制把關。
- 敏感憑證僅存於 `.env`（不入 Git）或透過 `core/security.py` 加密後存於 SQLite；回傳前端一律遮罩；前端表單禁止預填遮罩值覆蓋既有密鑰。

---

## 7. 演進里程碑總覽與當前執行階段（M7 – M16 & Phase 2B / 3）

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
   - 新增 `proactive/break_bridge.py` 將護眼微休息轉為人設對話寫入主串；新增 `channels/discord/notify_dispatch.py` 支援 `#notify` 單行純通知 Emoji 核銷；`proactive/context_guard.py` 唯讀整合 `presence/engine.py` 在席狀態。

### 7.3 Milestone 13D / 13D.1 — 統一 AI 供應商連線池 ＋ 五角色模型路由中心（已完成，`v0.11.1`）
- 單一 `llm_providers` 連線池管理 Base URL、API Key 與完整 `/v1/models` 探測清單（移除 `.slice(0, 8)` 人工截斷）。
- 新增五角色模型分配表（`chat` / `worker` / `embedding` / `vision` / `decision`），後端統一透過 `llm/roles.py` 與 `llm/factory.py` 提供 `get_llm_client_for_role(db, role)` 與 `resolve_role_endpoint(db, role)`（含舊鍵平滑遷移）。
- 瘦身 `SemanticMemoryPanel` 與 `ProactiveCompanionPanel` 移除重複表單；補齊 `llm/text_utils.py`、`memory_consolidation/` 一鍵去重清理、`proactive/` 錯誤診斷，以及安全遺忘墓碑全面覆蓋做夢、向量重建與混合檢索（`BUG-001`～`BUG-028` 全數清零）。

### 7.4 Milestone 14A — 多模態圖片與 PDF 閱讀（已完成，`v0.12.0`，135/135 pytest 全過）
1. **方案 C（黃金混合視覺橋接 — `agent/vision_bridge.py`）**：
   - 透過 `llm/roles.py` 同時解析 `vision` 與 `chat` 生效端點：不同模型或需多頁分批閱讀的掃描 PDF 採兩階段「眼睛＋大腦」（先呼叫 `vision`，`tools=None`，單批上限 4 張圖，產出結構化摘錄並首行標註 `[CATEGORY: <file_category>]` 再交由 `chat`）；同一多模態模型且單次直讀圖片走 Fast Path 直連（遇 HTTP 400 自動降級兩階段）。
2. **純輕量影像與 PDF 處理（`agent/attachments.py` / `attachment_media.py` ＋ `frontend/src/utils/pdfSplitter.ts`）**：
   - 圖片經 `Pillow` 執行 `ImageOps.exif_transpose()` 轉正、等比縮放長邊 $\le 1600\text{px}$、壓縮為品質 85 JPEG/WebP 落盤於 `data/attachments/YYYY-MM/`。
   - 文字型 PDF 由 `pypdf` 抽取純文字；掃描圖片型 PDF（抽字 $< 50$ 字）擷取內嵌頁圖交由 `vision` 分批辨識。
   - 前端 `pdf-lib` 偵測大份 PDF（$> 15\text{ MB}$ 或 $> 20\text{ 頁}$）自動拆分為每批 `10` 頁（上傳分片上限 10 批），標記共用 `batch_group_id` 與 `page_range`。
3. **30 天原檔自動清理 ＋ 釘選保護 ＋ 月度回顧主動詢問**：預設 `expires_at = created_at + 30 days`、`is_pinned = 0`；支援 `pin_attachment` 與前端 `📌` 釘選保護；到期未釘選僅刪實體原檔並寫入 `file_deleted_at`，永久保留 `extracted_text`；月報結尾主動詢問是否釘選。
4. **Discord 拍發票／丟 PDF 無縫整合**：放行「僅傳圖／PDF、不打字」訊息，自動下載落盤並走同一套 `vision_bridge` ＋ Agent 管線。

### 7.5 Milestone 14B & M14B.1 — 選配 Decision 決策閘門與原生 System One 雙協議（已完成，`v0.13.0` / `v0.13.1`）
1. **Gate 1（對話前置分流 — `agent/loop.py` ＋ `agent/tool_selector.py` ＋ `decision/service.py`）**：
   - 重排單輪流水線：附件落盤與 `vision_bridge.prepare_multimodal_turn` 提前至 Gate 1 之前；Gate 1 執行於 `build_auto_recall_block` 與 `build_system_prompt` 之前。
   - 單次合併決策（`4.0s` 硬逾時）：回傳 `tool_domains`、`needs_memory_recall`、`user_mood_energy` + `tone_hint`、`target_file_categories`、`confidence`（$< 0.60$ 或異常／逾時 Fail-Open）。
   - **5 大零成本活躍狀態硬鎖（$< 1\text{ms}$）**：`final_domains = (decision_domains | hard_locked_domains) - disabled_feature_domains`（① 本會話 24h 內 `pending` 記帳草稿鎖 `finance`；② 未過期 `pending` 遺忘計畫鎖 `forget`；③ 近 6h `pending` 通知鎖 `notification`；④ 番茄鐘 `running/paused` 鎖 `schedule` 且前輪工具域黏著 1 輪；⑤ 本輪有附件鎖 `attachment`，`receipt_invoice` 加鎖 `finance`、`schedule_poster` 加鎖 `schedule`、未分類圖片保底加鎖 `finance + schedule`）。
   - `save_user_preference` 永遠常駐；未命中 `finance` 略過 `build_firefly_context_block` 省 HTTP 請求。
2. **Gate 2（安全遺忘客觀確認鎖 — `agent/forget_tools.py`）**：同輪呼叫過 `plan_forget_memory` 嚴禁同輪執行 `execute_forget_plan`；`decision` 就緒時須 `is_unambiguous_consent == True` 且 `confidence >= 0.90` 才放行，否則拒絕並保留 `plan_token`。
3. **Gate 3（語意級桌前靜默裁決 ＋ 零阻塞行程快取）**：優先序為 L1 `away_schedule_keywords`（必靜默）＞ L1 `desk_work_keywords`／系統白名單（必放行）＞ 未知灰色標題查 `core/schedule_verdict_cache`（鍵 `(schedule_id, normalized_title)`，TTL 對齊 `end_utc`）。`presence/away_guard.py` 僅 $O(1)$ 同步讀取，未命中透過 `ScheduleDeskVerdictRequestedEvent` 非阻塞預熱。
4. **M14A 健檢 5 項邊界修復**：`history.py` 為附有附件之 `user` 訊息補單行標記；刪除 `channels/discord/message_handler.py` 重複之第 2 次 `UserRepliedEvent`；`list_attachments` 預設過濾 `message_id IS NOT NULL` ＋ 04:15 排程清理逾 24h 孤兒暫存上傳檔；`tool_selector.py` 與 `tools.py` 補齊 `feature_habits_enabled` / `feature_diary_enabled` 雙層過濾。
5. **M14B.1 (`v0.13.1`) 原生 System One 雙協議**：新增 `llm/decision_client.py`、`decision/systemone_adapter.py`、`decision_api_protocol`（`auto` / `systemone` / `chat_json`）自動適配 `/v1/systemone` 零輸出 Token 平行問卷，並於 `schedule_verdict_cache.py` 加入 10 分鐘失敗冷卻負快取。

### 7.6 Milestone 15A – 15C-Iki-3.1 — 溫暖陪伴系重塑、2.5D 舞台與 10 檔混傳（已完成，`v0.14.0`–`v0.16.3`）
- **M15A – M15B-3 (`v0.14.0`–`v0.15.2`)**：暖陽書房 / 暖炭咖啡雙主題全站重塑、無頂部橫條可收合側邊欄、`AmbientDotWave` / `WarmInteractiveCard` / `WarmSelect`、總覽 8:4 單屏 Bento ＋ `daily_series` `[每日|累計|分類]` 橫向柱狀圖 ＋ 右上 HoloCubic 首屏時鐘 ＋ 交易／待辦點擊彈窗修改與刪除、設定頁兩大折疊分類卡片 ＋ 雙語 `GuideDocModal`、移除預設重複 90m 喝水規則、提醒待辦雙向解耦聯動（`NotificationAckedEvent` $\leftrightarrow$ `ScheduleChangedEvent`）、Windows 一鍵 `.bat` 啟動器。
- **M15C-Iki-1~3.1 (`v0.16.0`–`v0.16.3`)**：`zeikar/iki` 2.5D 單實例浮動圓形舞台（`official/` 進 Git ＋ `custom/` `.gitignore` 隔離且 Docker 保留打包）、`player.setView(...)` 頭肩特寫、`PomodoroAvatarRing` 鼠尾草綠番茄鐘進度環、Decision **Gate 4 表情動作導演**（`2.5s` 逾時 ＋ 動態 `.iki` 能力註冊表 ＋ 零成本啟發式降級）、夥伴主動回傳附件 `send_attachment` + `message_attachment_refs`（Web & Discord `discord.File` 同步）、對話左右兩欄獨立收合純淨置中模式、單輪統一放寬至 **10 個混合附件**（圖片 $> 4$ 張分批每批 4 張、合併摘錄總預算 `24,000` 字公平截斷）。

### 7.7 Milestone 15D — 多人格記憶分層與切換體驗（`v0.17.0` / `v0.17.1`，本次執行）
- **M15D-1（`v0.17.0`，純後端，見 `docs/M15D_1_BACKEND_PROMPT.md`）**：
  1. 7 支高危後端檔預先拆分減壓（確保 `loop.py <= 299` 行，全庫 `<= 300` 行）。
  2. SQLite 4 表冪等無損遷移與回填（`personas.avatar_pack_id`、`conversations.persona_id`、`relationship_policies` 重建 `UNIQUE(persona_id, policy_key)` 無硬 SQL FK、`interaction_signals.persona_id`）。
  3. 方案甲按人格獨立今日主串、跨人格防模仿交接背景（`continuity.py`）、舊會話續聊防串味鎖、主動陪伴／月報鎖定 `persona_id`、Discord 3-tuple 反應追蹤、L2 檢索附帶說話者人格名。
  4. L4 做夢雙軌拆解（層 A 客觀中性共用 ＋ 層 B 按活躍人格獨立覆盤）與 `crud`/`cleanup`/`overview`/`exporter`/`router` 按 `persona_id` 隔離。
- **M15D-2（`v0.17.1`，純前端，緊接 M15D-1）**：
  1. 高危前端檔減壓（`PersonaEditorModal`, `MemoryDreamingPanel`, `AgentPage`, `api/agent.ts`）。
  2. 人格設定頁選配綁定 `.iki` 外觀（零衝突：主動切換人格或儲存啟用人格才觸發 `useAvatarStore.selectPack` 換裝並同步 Gate 4 能力，重整不覆蓋設定頁手動頭像）。
  3. 聊天室快速切換人格 ＋ 自動載入該人格今日主串（無則明確清空 `activeConvId = null` 防誤寫舊串）。
  4. 做夢中心監聽 `activePersona.id` 並明確標註僅顯示／編輯／清理該人格的相處策略。

### 7.8 後續排程
- **M15C-2**：邊框散步像素小貓精靈（`frontend/public/assets/pets/{official,custom}/`）。
- **M16**：前端 `react-i18next` 多語系語料提取與 `v1.0.0` 正式開源發佈。
- **Phase 2B / 3**：實體 HoloCubic Lua/LVGL App、Push-to-Talk 語音輸入與 TTS 口型同步（直連 `IkiAvatarCanvas` 的 `MouthOpen` 預留口型與模型內建 `occlusion` 防衝突機制）。

---

## 附錄：v2.10 $\to$ v2.11 關鍵規格變更摘要

| 項目 | v2.10 舊規格（已淘汰） | v2.11 現行規格（已更新） |
| :--- | :--- | :--- |
| 決策閘門數量與協議 | Gate 1–3、單一 OpenAI Chat JSON、`decision/` 每檔 $\le 200$ 行 | Gate 1–4（新增 Gate 4 表情導演）、System One + Chat JSON 雙協議 ＋ 10 分鐘失敗冷卻、`decision/` 每檔 $\le 240$ 行 |
| 每日主對話機制 | 全站單一共享 `channel='main'` | 方案甲按 `(channel='main', persona_id)` 各自獨立持有，同日切換不封存前任主串 |
| 跨日前情提要 | 同串最多 6 則、$\le 900$ 字 | `continuity.py` 雙小節合計 $\le 1100$ 字（同人格 48h 最多 4 則 ＋ 另一人格 24h 最多 4 則附防模仿護欄） |
| `relationship_policies` | 單欄 `policy_key UNIQUE`（全人格共用） | 重建為 `persona_id INTEGER NOT NULL DEFAULT 1`（無硬 FK）＋ `UNIQUE(persona_id, policy_key)`，上限 8 條／5 條 `paused` GC 按人格隔離 |
| 單輪附件上限與回傳 | 4 獨立檔（或 10 片同 `batch_group_id` PDF）、27 顆工具 | 統一放寬至 10 個混合附件（$>4$ 圖分批、24,000 字配額）、28 顆工具（新增 `send_attachment` + `message_attachment_refs`） |
| 預設主動喝水規則 | 預設存在 90m `hydration` 規則（`desk_only=1`） | 已移除預設重複的 90m 喝水規則（由 `migration_removed_default_hydration_rule` 記錄），改由微休息引擎統一負責 |
| 前端導覽與總覽圖表 | 頂部 5 格 `Navbar` ＋ `CategoryDonutCard` 圓餅圖 | 無頂部橫條可收合 `Sidebar` ＋ Bento 8:4 單屏總覽（`FinanceChartView` 橫向柱狀圖 ＋ `daily_series`）＋ HoloCubic 右上大時鐘 ＋ `zeikar/iki` 2.5D 浮動舞台 |