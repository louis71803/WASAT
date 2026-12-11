# Phase 2A 擴充評估：Google Calendar & Tasks 選配聯動

> **結論先行**：這是一個非常加分的想法，**完全適合放在 Phase 2A（與 Discord Bot 同梯次的選配外掛）**，不需改動目前的 Phase 1（Milestone 5）開發計畫。受惠於我們前期設計的 **EventBus 事件匯流排＋模組化架構**，未來接上去時**不需要重寫核心**，前後端都只需要做極小範圍的增量掛載。

---

## 1. Milestone 4 審查結果（全數過關）

剛才完成的 Milestone 4 表現依然維持高水準：
- **紅線全守住**：`main.py` 72 行（< 80）、全部檔案 < 275 行（< 300）、`cubic_gateway` 依然零依賴 `agent`/`llm`、`ruff` 0 錯誤、`pytest` 23 項全過。
- **關鍵細節皆到位**：Firefly `422` vs `503` 分流、TWD/EUR 多幣別防呆統計、`Draft → Confirm` 兩階段記帳防誤寫、1–2 字中文搜尋降級 `LIKE`，以及台北/都柏林跨時區動態注入與 UTC 比對全部落地。
- **建議行動**：直接做 Milestone 4 的 `git commit`，立刻推進 **Milestone 5（React 統一介面與 Virtual Cubic）**，先把 Phase 1 完整閉環跑出來。

---

## 2. 為什麼 Google 日曆 / Tasks 非常適合放在 Phase 2A？

這項功能完美補強了 W.A.S.A.T. 在「外出情境」的最後一塊拼圖，讓你完全不必自己寫手機 App：
- **Discord Bot（Phase 2A）**：負責「輸入與推播」（在外面用打字/語音跟 Agent 記帳、加行程、收提醒）。
- **Google Calendar + Tasks（Phase 2A）**：負責「原生手機檢視與系統級通知」（直接用手機內建桌面小工具一眼看今日行程與待辦清單）。
- **為何不放進現在的 Phase 1**：Google OAuth 2.0 授權流程與雙向同步衝突處理需要額外設定 GCP 憑證與測試，放進 Phase 2A 才不會拖慢目前剩餘天數的 Phase 1 前端衝刺。

---

## 3. 具體應該放在架構的哪裡？

因為是「選配的外部同步外掛」，建議放在獨立的 **`backend/app/integrations/google/`** 目錄，並將依賴列在 `requirements-optional.txt`（或直接用專案現有的 `httpx` 呼叫 Google REST API，既免裝龐大的同步版 `google-api-python-client`，又天然非同步不阻塞 FastAPI）。

```text
backend/app/
├── integrations/                 # (Phase 2A 新增) 外部服務選配整合層
│   └── google/
│       ├── oauth.py              # OAuth 2.0 授權網址、Callback 換 Token、自動 Refresh
│       ├── calendar_client.py    # 封裝 Google Calendar API v3（對應 kind="schedule" / "reminder"）
│       ├── tasks_client.py       # 封裝 Google Tasks API v1（對應 kind="todo"）
│       ├── sync_service.py       # 訂閱 EventBus 即時推送 + APScheduler 定時拉取變更
│       └── router.py             # /api/v1/integrations/google/*（授權、開關、手動同步）
```

### 資料對應關係
- `schedule_items`（`kind = "schedule"` 或 `"reminder"`） ↔ **Google Calendar**（帶完整 IANA 時區，飛愛爾蘭自動切換夏令時間）
- `schedule_items`（`kind = "todo"`） ↔ **Google Tasks**（含完成狀態 `pending` / `done` 同步）

---

## 4. 會改到哪些資料與前後端檔案？（影響範圍盤點）

前後端確實都會動到，但因為我們採用事件驅動與分層設計，**完全不會動到 `agent/`、`finance/`、`llm/` 或 `cubic_gateway/`**，所有變更都是「低侵入增量」：

### A. 資料庫（SQLite）— 不改舊表，只加 1 張對應表
**不建議**直接修改 `schedule_items` 塞一堆 `google_event_id` 欄位（未來如果還想接 Apple CalDAV 或 Notion 會很髒）。
只要新增一張獨立的映射表 **`external_sync_links`**：

| 欄位 | 說明 |
| :--- | :--- |
| `id` (PK) | 映射編號 |
| `local_item_id` (FK) | 對應 `schedule_items.id` |
| `provider` | `"google_calendar"` 或 `"google_tasks"` |
| `external_id` | Google 端回傳的 Event ID / Task ID |
| `external_etag` | Google 回傳的版本戳記（用來判斷誰比較新，避免同步迴圈） |
| `last_synced_at` | 最後同步時間（UTC） |

*註：Google OAuth 的 `access_token` 與 `refresh_token` 直接複用現有的 `app_settings` 表 + `core/security.py`（Fernet 加密），零額外設定表！*

### B. 後端（`backend/`）— 僅極小改動
1. **`core/events.py`**：補上 `ScheduleChangedEvent` 與 `ScheduleDeletedEvent`（約 15 行）。
2. **`scheduler/service.py`**：在新增/修改/刪除 `schedule_items` 成功後各發佈一行 Event（約 10 行）。
   - **神奇的解耦效果**：當 Agent 透過 `create_schedule` 幫你排好明天下午 3 點開會，`scheduler` 存進 SQLite 並發佈事件，Google 外掛監聽到就會自動推上你的 Google 日曆，**`agent/` 完全不用改任何一行程式碼**！
3. **`integrations/google/*`**：全新的獨立模組（未啟用時對系統零影響）。
4. **`main.py`**：透過 Router 註冊 helper 掛載新路由（仍維持 < 80 行紅線）。

### C. 前端（`frontend/`）— 幾乎只改設定頁
1. **`pages/SettingsPage.tsx`**（主要改動）：新增一張「外部日曆與待辦整合（Google）」卡片，包含：
   - 輸入 Google OAuth `Client ID` / `Client Secret`（或點擊「連結 Google 帳號」按鈕）。
   - 兩個選配開關：`[✓] 同步排程到 Google 日曆`、`[✓] 同步待辦到 Google Tasks`。
   - 連線狀態顯示與一顆「立即同步」按鈕。
2. **`pages/TimelinePage.tsx`**（輕量視覺加分）：在已同步的排程/待辦旁顯示一個小小的 Google 同步圖示即可。
3. **`DashboardPage` / `AgentPage` / `VirtualCubic`**：**完全不需要修改**。

---

## 5. 提前知道的兩個實戰細節（開源友善提醒）

1. **分階段做同步最穩**：Phase 2A 第一步建議先做 **「單向推送（W.A.S.A.T. → Google）」**，保證零衝突且能馬上在手機看到 Agent 幫你排的行程；穩定後第二步再加上 **「定時拉取（Google → W.A.S.A.T.）」**（用 `APScheduler` 每 10–15 分鐘透過 `syncToken` 增量拉取），升級成完整雙向同步。
2. **Google OAuth 自託管限制提醒**：開源專案讓使用者用自己的 GCP 專案建立 OAuth Client 時，若 OAuth 同意畫面停留在「測試模式（Testing）」，Google 的 `refresh_token` 每 7 天會過期一次；若改為「正式發布（Production，未驗證個人自用）」或使用 Service Account 共享單一專日曆，即可長期免重新登入。這點在 Phase 2A 寫說明文件時順手標註給開源使用者即可。