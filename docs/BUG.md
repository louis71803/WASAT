# W.A.S.A.T. Bug & UX Issue Tracker (`BUG.md`)

> **最後更新**：2026-12-17（結案 `BUG-016` 與 `BUG-017` — Milestone 13C.1 `v0.9.6` 熱修完成）  
> **目前待修清單**：無（全數已結案）

---

## 一、待修清單

| ID | 優先級 | 修復難度 | 問題摘要 | 影響模組 | 狀態 |
| :--- | :---: | :---: | :--- | :--- | :---: |
| *（目前無未結案項目）* | — | — | — | — | — |

---

## 二、歷史已修復封存（已結案）

| ID | 問題摘要 | 影響模組 | 狀態 |
| :--- | :--- | :--- | :---: |
| **BUG-001 ~ 005** | Port 8000 串線、會話封存刪除、30 天視窗、人設 Modal、輸入換行 | Core / Agent / Frontend | `[x] Resolved (v0.1.1)` |
| **BUG-006 ~ 009** | 單日日曆漏查、1439 分鐘假全天、番茄鐘漂移與時間感、過去日曆混入待辦 | Scheduler / Timeline | `[x] Resolved (v0.6.1)` |
| **M13A 順修** | `[MM/DD HH:MM]` 時間戳回音 & HoloCubic 待機 `NEXT` 卡在過期「天文社星趴」 | Agent / Cubic Gateway | `[x] Resolved (v0.8.0)` |
| **BUG-010 ~ 011** | 記帳帳戶 `(TWD)` 後綴正規化 & 核對當前時間與防複讀 | Finance / Agent | `[x] Resolved (v0.8.1)` |
| **BUG-012 ~ 015** | 空白新對話殭屍草稿、氣泡分段退化、通知中心 Portal 破版、記憶彈出編輯視窗 | Finance / Agent / Frontend | `[x] Resolved (v0.9.5)` |
| **BUG-016** | 設定頁「在席偵測與 20-20-20 微休息」連續久坐時間與休息倒數未自動更新（後端 `get_status()` 牆鐘即時差值 ＋ 前端 5 秒可見分頁輪詢與 1 秒本地平滑遞增） | `frontend/src/components/settings/BreakPresencePanel.tsx`、`backend/app/presence/engine.py` | `[x] Resolved (v0.9.6)` |
| **BUG-017** | Windows 本機 `tools/presence_agent.py` 監聽不到／卡在瀏覽器備援（後端雙軌獨立心跳槽 `_host_heartbeat`/`_browser_heartbeat` 60 秒內嚴格優先宿主機 ＋ `host_connected` ＋ `apply_config()`；代理端 32-bit 無號 `LASTINPUTINFO.dwTime` 計算、預設 `http://127.0.0.1:3000`、`pythonw` 安全 `_log()` 與清楚診斷日誌） | `tools/presence_agent.py`、`backend/app/presence/{engine,router,schemas,break_ops}.py` | `[x] Resolved (v0.9.6)` |
