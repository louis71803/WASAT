# W.A.S.A.T. Bug & UX Issue Tracker (`BUG.md`)

> **最後更新**：2026-12-18（結案 `BUG-018`～`BUG-020` 於 `v0.10.2` 熱修）  
> **目前待修目標階段**：無（所有已知 Bug 已結案）

---

## 一、待修清單（Milestone 13C.2 快速熱修）

| ID | 優先級 | 修復難度 | 問題摘要 | 影響模組 | 狀態 |
| :--- | :---: | :---: | :--- | :--- | :---: |
| **BUG-018** | 🔴 P0 | ⭐ 輕量 | `proactive` 的「喝水與伸展提醒」（`desk_only=1`）未與「宿主機在席偵測與 20-20-20 微休息引擎」聯動，人在外面不在電腦前（且當下剛好無進行中行程）時仍會跳伸展提醒 | `backend/app/proactive/context_guard.py`、`backend/app/presence/engine.py` | `[x] Resolved (v0.10.2)` |
| **BUG-019** | 🟠 P1 | ⭐⭐ 中等 | ① 20-20-20 護眼／微休息未與 Agent 人設聯動；② Discord `#notify` 出現長篇對話、未落實「`#notify` 僅單行純提醒（支援 Emoji 核銷）＋ `#chat` 負責夥伴對話聊天與確認」的雙邊反饋分流 | `backend/app/presence/engine.py`、`backend/app/proactive/{service.py, reminders.py, break_bridge.py}`、`backend/app/channels/discord/{manager.py, message_handler.py, notify_dispatch.py}` | `[x] Resolved (v0.10.2)` |
| **BUG-020** | 🟠 P1 | ⭐⭐ 輕量 | 已按下確認寫入 Firefly III 的交易無法透過 Agent 回頭修改標籤（如補上 `Needs`）、分類或品項 | `backend/app/finance/{client.py, schemas.py, transactions.py, router.py}`、`backend/app/agent/{finance_tools.py, tool_definitions.py, tools.py}` | `[x] Resolved (v0.10.2)` |

---

### BUG-018：桌前提醒未連通宿主機在席偵測（人在外面還叫伸展）
- **現象**：21:56 人在外面不在電腦前（天文社社課剛結束或未命中進行中行程），`proactive_rules` 的 `喝水與伸展提醒`（每 90 分鐘、`desk_only=1`）依然觸發推播。
- **根因**：`proactive/context_guard.py` 目前只檢查番茄鐘與 Google 日曆進行中行程，尚未查詢 `presence/engine.py` 的真實宿主機在席狀態（`active` / `idle` / `away`）。
- **修法**：
  1. 在 `proactive/context_guard.py` 的 `evaluate_desk_context_guard` 補上宿主機在席檢查：只要使用者啟用了 `presence_host_enabled` 或 `break_engine_enabled`，若 `presence_engine` 目前判定為 `away`（超過 60 秒無心跳）或 `idle`（`idle_sec >= idle_pause_sec`），直接靜默略過並回傳 `skipped_reason = "user_away_from_desk"`（或 `"user_idle_from_desk"`），絕不呼叫 LLM 也不建通知。
  2. 若兩者皆未啟用（如既有單元測試或未開在席偵測的用戶），平滑維持原行程＋番茄鐘守衛邏輯，確保 100% 向後相容。

### BUG-019：護眼微休息未與 Agent 聯動 ＋ `#notify` 單行純通知 / `#chat` 人設對話雙邊反饋分流
- **現象**：
  1. 20-20-20 護眼提醒（`眨眼深呼吸`、`遠眺放鬆肩頸`、`20-20-20 護眼`）只靠靜態字卡推至 `#notify`，完全未與 Agent 人設聯動。
  2. `#notify` 頻道裡的主動提醒（如 `喝水與伸展提醒`）夾帶整段長篇對話，使用者想順便聊天或回話確認是否做到時很不自然；且在 `#notify` 對提醒點 `👍` Emoji 時尚未自動核銷對應的 `notifications` 紀錄。
- **修法**：
  1. **護眼／微休息聯動 Agent 人設**：透過 `EventBus` 由 `proactive`（新增小模組 `proactive/break_bridge.py` 維持零循環依賴）訂閱 `BreakTriggeredEvent`；開啟 Discord 推播（或聯動開關）時，由背景 Worker LLM 套用當前啟用人設與 L1 畫像，將當次休息建議改寫為 1–2 句自然口語對話（LLM 離線則平滑降級為原建議文案）。
  2. **雙邊分流與共享主對話銜接**：
     - **`#notify` 嚴格單行化**：推送任何提醒／主動陪伴／護眼微休息至獨立 `#notify` 頻道時，**只發送單行標題**（例如 `✨ **眨眼深呼吸**`、`✨ **喝水與伸展提醒**`），保持通知欄極度乾淨。
     - **`#notify` Emoji 自動核銷**：快取 `#notify` 訊息 ID 與 `notification_id` 對應；白名單用戶點 `👍`/`✅`/`❤️`/`👌` 等正向表情自動呼叫 `acknowledge_notification(..., status="done", channel="discord")`，點 `❌`/`👎`/`🚫` 標為 `dismissed`（即時連動 Cubic 歸位與通知中心履約統計，並寫入 `interaction_signals`）。
     - **`#chat` 人設對話＋聊天確認**：將人設生成的對話內容寫入**今日共享主對話串**（`get_active_daily_conversation(db, create_if_missing=True)`，絕不汙染歷史舊串），並以分段氣泡發送至 `#chat`。如此在 `#chat` 聊天回覆「剛做完伸展囉」即可自然續聊並呼叫 `acknowledge_notification` 核銷，達成 `#notify`（Emoji）與 `#chat`（對話）雙邊都能反饋！

### BUG-020：Firefly III 已入帳交易無法由 Agent 回頭修改標籤／分類
- **現象**：使用者不小心先按了記帳確認卡寫入 Firefly III，想在 Discord 請 Agent 補上或修改標籤為 `Needs` 時，系統缺乏更新已入帳交易的 API 與工具。
- **修法**：
  1. `backend/app/finance/client.py` 新增 `get_transaction(tx_id)` 與 `update_transaction(tx_id, ...)`：先呼叫 `GET /api/v1/transactions/{id}` 取得完整現有欄位與 `transaction_journal_id`，僅安全覆寫使用者指定的欄位（`tags`、`category_name`、`description`、`amount`、`date`、`source_name`、`destination_name`、`notes`），再呼叫 `PUT /api/v1/transactions/{id}`，避免清空其他欄位。
  2. `backend/app/finance/transactions.py` & `router.py` 新增 `PATCH /api/v1/finance/transactions/{tx_id}`。
  3. `backend/app/agent/finance_tools.py`、`tool_definitions.py`、`tools.py` 新增 `list_recent_transactions(limit=10)` 與 `update_transaction(tx_id, tags?, category?, title?, amount?, ...)` 工具（帶帳戶名稱正規化防呆），讓 Agent 在 Web／Discord 都能直接幫使用者修正剛入帳的標籤、分類或金額。

---

## 二、歷史已修復封存（已結案）

| ID | 問題摘要 | 狀態 |
| :--- | :--- | :---: |
| **BUG-001 ~ 005** | Port 8000 串線、會話封存刪除、30 天視窗、人設 Modal、輸入換行 | `[x] Resolved (v0.1.1)` |
| **BUG-006 ~ 009** | 單日日曆漏查、1439 分鐘假全天、番茄鐘漂移與時間感、過去日曆混入待辦 | `[x] Resolved (v0.6.1)` |
| **M13A 順修** | `[MM/DD HH:MM]` 時間戳回音 & HoloCubic 待機 `NEXT` 卡在過期「天文社星趴」 | `[x] Resolved (v0.8.0)` |
| **BUG-010 ~ 011** | 記帳帳戶 `(TWD)` 後綴正規化 & 核對當前時間與防複讀 | `[x] Resolved (v0.8.1)` |
| **BUG-012 ~ 015** | 空白新對話殭屍草稿、氣泡分段退化、通知中心 Portal 破版、記憶彈出編輯視窗 | `[x] Resolved (v0.9.5)` |
| **BUG-016 ~ 017** | 設定頁在席倒數自動更新 & Windows 雙軌心跳防覆寫 / 32-bit Tick 溢位修正 | `[x] Resolved (v0.10.1)` |
| **BUG-018 ~ 020** | 桌前提醒聯動宿主機在席偵測、護眼人設橋接＋`#notify`單行/Emoji核銷＋`#chat`分流、Firefly 已入帳交易更新 API 與 Agent 工具 | `[x] Resolved (v0.10.2)` |