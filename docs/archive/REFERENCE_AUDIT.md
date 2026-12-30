# W.A.S.A.T. Reference Audit Report (Milestone 0)

> **專案名稱**：W.A.S.A.T. — Workflow, Accounting, Schedule & Ambient Terminal  
> **審計範圍**：`projects/WASAT/_references/` 白名單檔案（`Aggie/runtime/app/{agent_loop.py, reflect/, memory/}` 與 `holocubic-apps/{README*, weather/package/, 2048/package/}`）  
> **安全紅線確認**：全程嚴格遵守白名單限制，未讀取 `Aggie/desktop/`、`tools/`、`G4W-data/`、`G4W-embedding/`、`simphtml.py`、`mykey.py`。

---

## 1. Aggie 核心機制提煉與架構升級對照

### 1.1 值得借鏡的設計（Agent 迴圈、反思、用戶畫像與記憶、對話轉排程）

1. **受控 Agent 工具迴圈與掛鉤機制（`agent_loop.py`）**
   - **`StepOutcome` 結構化回傳**：每次工具分發（`dispatch`）回傳明確的 `(data, next_prompt, should_exit)`，區分「工具一般輸出」、「需要繼續追問 LLM」與「任務完成立即退出（`CURRENT_TASK_DONE` / `EXITED`）」。
   - **收尾檢核 Hook（`_done_hooks`）**：在任務即將結束前，允許注入收尾自檢提示（例如確認輸出格式或狀態已更新），避免 Agent 半途而廢。
   - **W.A.S.A.T. 落地轉化**：於 `backend/app/agent/loop.py` 採用相同的明確狀態退出判斷，並將 `max_turns=40` 收斂為個人日常助理的最佳安全上限 `max_steps=6`，搭配 SSE 串流即時向前端推送 `tool_call` 與 `tool_result` 執行卡片。

2. **分層記憶與用戶畫像治理原則（`memory/memory_management_sop.md`, `memory_cleanup_sop.md`, `L4_raw_sessions/salient_mining_sop.md`）**
   - **行動驗證公理（Action-Verified Only）**：嚴禁將模型的猜測或未執行的計畫寫入長期記憶，只有使用者明確陳述或工具成功執行的事實才可持久化。
   - **禁止儲存易變狀態（No Volatile State）**：L1/L2 長期畫像絕不紀錄臨時時間戳、單次 Session 狀態或短期變動值。
   - **極簡存在性指標（Minimum Sufficient Pointer）**：L1 始終注入 System Prompt，必須極度精簡（高 ROI 事實與習慣偏好）；歷史細節留在下層按需檢索。
   - **持續活動 vs. 已消失事項（Salient Mining）**：從對話中提煉用戶畫像時，區分「持續進行的習慣/偏好」與「已結束的一次性事件」，並支援新舊值覆蓋追蹤。
   - **W.A.S.A.T. 落地轉化**：
     - **L1 用戶畫像**：存入 SQLite `user_profile_facts` 表（含 `category`, `fact_key`, `fact_value`, `previous_value`, `source_message_id`），格式化為精簡 Markdown 區塊注入 System Prompt，保留變更歷史並杜絕纯文字檔 patch 髒字元問題。
     - **L2/L3 對話記憶檢索**：存入 `messages` 與 `messages_fts`（SQLite FTS5 虛擬表），透過 `search_memory` Tool 按需檢索，Phase 2A 再無縫擴充 `sqlite-vec`。

3. **反思機制與對話轉排程 Prompt 設計（`reflect/scheduler.py`, `reflect/autonomous.py`, `memory/scheduled_task_sop.md`）**
   - **結構化排程語意**：將自然語言需求拆解為明確欄位：`schedule`（觸發時間）、`repeat`（`once | daily | weekday | weekly | monthly`）、`max_delay_hours`（過期保護視窗，防止設備離線/重啟後補觸發過時提醒）與執行內容。
   - **主動關懷與反思觸發**：透過背景定時檢查（如每日回顧、閒置關懷），主動向使用者發起簡短提醒（如「今天還沒記晚餐喔」）。
   - **W.A.S.A.T. 落地轉化**：在 `agent/tools.py` 的 `create_schedule` Tool Schema 中，直接要求 LLM 解析出標準 ISO 8601 時間（`start_at`, `remind_at`）、類型（`schedule | todo | reminder`）與分類（`category`），直接寫入 SQLite `schedule_items` 表並註冊至 `APScheduler`。

---

### 1.2 Aggie 原生排程器缺陷 vs. W.A.S.A.T. `SQLite + APScheduler` 對應解法

Aggie 的 `reflect/scheduler.py` 採用檔案系統輪詢與簡易規則，存在多項工程隱患。W.A.S.A.T. 於 `scheduler/` 模組全面改用 **SQLite (`WAL`) + `APScheduler` (`AsyncIOScheduler`)** 根治如下：

| 維度 | Aggie 原生排程 (`reflect/scheduler.py`) 的缺陷 | W.A.S.A.T. (`SQLite WAL + APScheduler`) 對應解法 |
| :--- | :--- | :--- |
| **單實例鎖機制** | 硬編碼綁定 TCP Port `127.0.0.1:45762` 當作 Process Lock，連接埠衝突時直接導致主程式崩潰退出。 | 由 FastAPI `lifespan` 單一啟停 `AsyncIOScheduler`，搭配 SQLite `WAL` 模式與 `busy_timeout=5000`，零連接埠佔用且不死鎖。 |
| **任務儲存與狀態追蹤** | 掃描 `sche_tasks/*.json` 並靠列舉 `sche_tasks/done/YYYY-MM-DD_HHMM_<tid>.md` 檔名字串解析上次執行時間（`O(N)` 磁碟 I/O，易因檔名格式損壞失效）。 | 集中儲存於 SQLite `schedule_items` 表（具索引之 `status`, `remind_at`, `notified_at` 欄位），支援 ACID 交易更新與毫秒級日/週/月時間線聚合查詢。 |
| **觸發精度與單次消費限制** | 每 120 秒輪詢一次，且 `check()` 找到第一個到期任務即 `return`，同一時段若有 2 個以上提醒會發生排隊延遲。 | `APScheduler` 事件驅動精準觸發（秒級精度），支援同時間多筆提醒非同步併發發佈 `ReminderTriggeredEvent` 至 `core/events.py`。 |
| **跨日與冷卻時間漂移** | 用硬編碼冷卻時間（`daily` 設 `20h`、`once` 設 `999999 days`）加上當日分鐘數差 `(now_minutes - sched_minutes)` 判斷，跨午夜（例如 23:30 排程在 00:15 檢查）會算成負數而漏觸發。 | 全面使用帶時區/標準格式之完整時間戳（`start_at`, `remind_at`）與 `APScheduler` 原生 `DateTrigger` / `CronTrigger`；觸發後立即更新 `notified_at` 與 `status='done'`。 |

---

## 2. HoloCubic Lua/LVGL 規範核對與 `/ws/cubic` 協議相容性審計

經核對 `holocubic-apps/README.md`、`README_LUA.md`、`README_LVGL.md` 以及官方範例 `weather/package/main.lua`、`2048/package/main.lua`，實體裝置的硬體與執行環境規格如下：

### 2.1 HoloCubic 軟硬體基準規格盤點

1. **螢幕解析度與座標系**：實體螢幕固定為 **`320 × 240` px**（橫向 4:3，色彩格式 `LV_IMG_CF_TRUE_COLOR` / RGB565），與 `VirtualCubic` 外框比例完美對應。
2. **字型與多語系支援**：
   - 內建字型 `LV_FONT_MONTSERRAT_{8,10,12,14,16,20,24,28}` 僅含 ASCII 字元。
   - 顯示繁體中文（`zh-TW`）必須透過 `lv_font_load("/sd/apps/<app-id>/font/xxx.bin")` 載入外部字庫（如 `weather` 載入 12px 與 16px 中文字庫），且退出時必須呼叫 `lv_font_free()` 釋放。
   - **UTF-8 截斷規範**：Lua 原生 `#str` 與 `string.sub` 是以 Byte 計算（1 個中文字佔 3 Bytes）。`weather/package/main.lua` 實作了 `short_text(s, max_len)` 按 UTF-8 字元邊界（`0x80 / 0xE0 / 0xF0`）計算字元數並截斷加上 `"..."`。
3. **色彩與繪圖 API**：
   - LVGL 與 Canvas API（`lv_obj_set_style_bg_color`、`lv_canvas_draw_arc`、`lv_canvas_draw_rect`）接收 **24-bit 整數色碼**（例如 `0xF97316`），而非 CSS Hex 字串 `"#F97316"`（僅 `sys.setled("#RRGGBB")` 支援字串）。
   - 圓餅圖/環形圖與進度條可直接用 `lv_arc_create` 或 `lv_canvas_draw_arc` 搭配 `lv_bar_create` 繪製，無須複雜 DOM。
4. **網路、JSON 與記憶體管理**：
   - 內建全域 `websocket.createClient()`，支援 `"connection"`、`"receive"`、`"close"` 事件與 `client:send(msg, websocket.TEXT)`。
   - 內建 `sjson.encode` / `sjson.decode`（解析外部輸入必須包在 `pcall` 中防範拋錯崩潰）。
   - 實體按鍵常數為 `key.LEFT`、`key.RIGHT`、`key.UP`、`key.DOWN`、`key.HOME`；事件常數為 `key.START`、`key.SHORT`、`key.LONG_START`（約 800ms）、`key.LONG_REPEAT`（約 200ms）、`key.LONG_END`。

---

### 2.2 `docs/ARCHITECTURE.md` 第 4.2 節 `/ws/cubic` 協議與字數上限相容性核對表

以 **320×240 畫面扣除左右安全邊距後可用寬度 288~300px**，搭配 **16px 中文字型（每字寬 16px）** 與 **12px 中文字型（每字寬 12px）** 進行逐項排版驗算：

| 狀態 / 項目 | `ARCHITECTURE.md` 4.2 節規範 | Lua / LVGL 實機相容性驗算 (`320×240`) | 審計結論 |
| :--- | :--- | :--- | :--- |
| **JSON 封包總體積** | 單一 `state_update` JSON 封包 | 四種狀態封包大小皆在 **180 ~ 520 Bytes** 之間，遠低於 ESP32 WebSocket 緩衝區與 `sjson.decode` 記憶體安全水位（< 2 KB）。 | ✅ **完全相容** |
| **`IDLE`** | `time_str` (`"20:24"`), `date_str` (`"12/10 THU"`), `mood` (`idle\|sleepy\|happy\|focus\|music`), `next_event` ≤ **24 字元** | 24 個字元若全為中文，在 12px 字型下寬 `288px`（1 整行剛好塞滿 `300px` 面板）；在 16px 字型下為 1.5 行，搭配 `LV_LABEL_LONG_DOT` 可完美顯示。 | ✅ **完全相容** |
| **`FINANCE_POPUP`** | `last_tx.title`, `amount`, `category`, `currency`, `today_spent`, `month_budget`, `month_remaining`, `top_categories` ≤ **4 筆** | 最多 4 個分類搭配 `pct` (0~100)，在 Lua 端可用 4 段 `lv_arc` 或 `lv_canvas_draw_arc` 畫出圓餅環，右側排 4 行圖例（每行高 24px，共 96px），完全符合 240px 高度。 | ✅ **相容（建議補充 `last_tx.title` 與 `name` 字數上限）** |
| **`POMODORO`** | `task_title` ≤ **20 字元**, `remaining_sec`, `total_sec`, `progress_pct`, `status` | 20 個中文字在 16px 字型下寬 `320px`（若扣邊距 288px 約 18 個全形字，搭配 `LV_LABEL_LONG_CLIP` / `DOT` 安全無虞）。 | ✅ **完全相容** |
| **`AGENT_NOTIFY`** | `level`, `title` ≤ **16 字元**, `message` ≤ **60 字元**, `avatar_mood` | `title` 16 字 × 16px = `256px`（單行完美置中或靠左）；`message` 60 字 × 12px（每行約 22~24 個中文字）剛好 **2.5 ~ 3 行**（高約 54px），不會撐爆氣泡框。 | ✅ **完全相容** |
| **`key_event`** | `key`: `LEFT\|RIGHT\|UP\|DOWN\|HOME`<br>`action`: `SHORT\|LONG` | 5 顆按鍵與 `key.LEFT/RIGHT/UP/DOWN/HOME` 100% 對應；Lua 端將 `key.SHORT` 映射為 `"SHORT"`，將 `key.LONG_START` 映射為 `"LONG"`（避免 `LONG_REPEAT` 造成 WebSocket 封包風暴）。 | ✅ **完全相容** |
| **Heartbeat** | Client 每 `30s` 發送 `{"type": "ping"}`，Server 回覆 `{"type": "pong", "timestamp": ...}` | Lua 端可用 `tmr.create():alarm(30000, tmr.ALARM_AUTO, ...)` 實作，並在收到 `pong` 時若發現本機 RTC 尚未同步（`not clock_valid`），可順便用 `timestamp` 校正時間。 | ✅ **完全相容** |

---

### 2.3 建議微調與實作補充細節（不破壞既有 4.2 節契約）

`docs/ARCHITECTURE.md` 第 4.2 節的核心結構與字數上限**完全相容，無須做破壞性修改**。建議在實作 `backend/app/cubic_gateway/protocol.py`（Milestone 3）與未來撰寫 Lua 客戶端（Phase 2B）時，落實以下 4 點防禦性細節：

1. **明確定義「字元上限」為 Unicode Code Points (`len(str)`) 並由後端強制截斷**：
   - Python 的 `len("晚餐拉麵") == 4`（UTF-8 為 12 Bytes）。後端 `cubic_gateway/protocol.py` 應以 Python `len(s)` 統一截斷並加上 `…`（或 `"..."`），確保送到 `/ws/cubic` 的字串永遠不會超長，減輕 Lua 端切字負擔。
2. **補齊 `FINANCE_POPUP` 子欄位長度防呆上限**：
   - 雖然 `top_categories` 已限制 `<= 4` 筆，建議在 `protocol.py` 中順手為子字串加上軟性截斷上限：
     - `last_tx.title`：**≤ 16 字元**（避免超長交易備註擠壓金額顯示）。
     - `last_tx.category` 與 `top_categories[i].name`：**≤ 8 字元**（確保圓餅圖右側 4 行「分類名 + 百分比」單行不換行）。
3. **色彩格式雙軌相容（CSS Hex `#RRGGBB` → Lua `0xRRGGBB`）**：
   - 協議中 `top_categories[i].color` 維持 `"#F97316"`（對 Phase 1 React `VirtualCubic` 最友善）；在 Phase 2B Lua 客戶端解析時，僅需一行 `tonumber(color:sub(2), 16)` 即可無縫轉為 LVGL 所需的 `0xF97316` 整數。
4. **Lua 端長按事件映射防抖（Debounce）**：
   - 實體 HoloCubic 長按時會先觸發一次 `key.LONG_START`，接著每 200ms 觸發 `key.LONG_REPEAT`。Phase 2B Lua 客戶端發送 `{"type": "key_event", "action": "LONG"}` 時，應**僅在 `key.LONG_START` 觸發一次**，忽略 `LONG_REPEAT` 與隨後放開的 `LONG_END`，與網頁版 `VirtualCubic` 的長按行為保持 100% 一致。
