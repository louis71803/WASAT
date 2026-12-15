# W.A.S.A.T. Phase 2A 執行順序評估與 Milestone 拆解

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 OpenClaw 對話**」與「單檔 ≤ 300 行」紀律，並依難度做模型分流。
> **最新進度**：`Phase 2A 核心功能與實戰打磨 100% 完成！`
> `M7 (✅) → M8/8.1 (✅ v0.2.0) → M9/9.1 (✅) → M10/10.1 (✅ v0.4.0) → M11A (✅ v0.5.0) → M11.1 (✅ v0.5.1) → M12 (✅ v0.6.0) → M12.1 (✅ v0.6.1) → [選配：M11B sqlite-vec / M13 i18n]`

## 1. Phase 2A 里程碑完成總覽（Milestone 7 – 12.1）

| 階段 | 狀態 | 對應項目 | 核心產出範圍（單一垂直切片） | 備註 |
| :--- | :---: | :--- | :--- | :--- |
| **M7** | ✅ 完成 | **習慣追蹤熱力圖** | `habits/`、`HabitsPage` 純 SVG 熱力圖與 Streak、打卡推播 Cubic | 已上線 |
| **M8 / 8.1** | ✅ 完成 (`v0.2.0`) | **主動陪伴 ＋ 標籤與 L1 管理** | `proactive/`、功能開關、人設 CRUD、Markdown 聊天室、Firefly 分類/Tags/Cash Account、L1 行內編輯刪除 | 已發版 |
| **M9 / 9.1** | ✅ 完成 | **Discord Bot ＋ 實測強化** | `channels/discord/`（6 顆零 Token 指令含 `/help`、即時開關、HITL 按鈕）、單輪多筆草稿與隔離、幣別繼承、習慣 `end_date` 與 `create_habit` | 已上線 |
| **M10 / 10.1** | ✅ 完成 (`v0.4.0`) | **提醒人設聯動 ＋ Google 單向推送** | 排程到點提醒人設化推播全通道、`integrations/google/`（純 `httpx` OAuth ＋ Calendar Event / Tasks 單向推送）、新對話與 OAuth Secret 防呆修復 | 已發版 |
| **M11A** | ✅ 完成 (`v0.5.0`) | **週目標習慣 ＋ 可選日記 ＋ 月報** | Agent 自動觸發 Google 推送、可勾選隱藏教學提示、週目標習慣（ISO 週連勝）、內嵌日記模組、月度自動總結報表（含 1 號 09:00 ＋ 晚開自動補跑） | 已發版 |
| **M11.1** | ✅ 完成 (`v0.5.1`) | **短期記憶視窗修復** | 修正對話歷史 `DESC -> reversed` 滑動視窗與孤兒 `tool` 邊界保護 | 已發版 |
| **M12** | ✅ 完成 (`v0.6.0`) | **Google 雙向同步 ＋ Agent 任務全控 ＋ 跨通道通知消音** | ① `loop.py` 拆出 `history.py`（235 行）並補齊工具輪次持久化<br>② 跨通道回覆自動消音（`UserRepliedEvent` + TTL 歸位 + 前端 `dismissedNotifyTimestamp`）<br>③ Agent 新增 `update_schedule`、`complete_schedule`、`delete_schedule` 工具<br>④ `integrations/google/` 雙向增量拉取（`syncToken`/`410` 重置、`updatedMin`、`external_etag`、`emit_event=False` 防迴圈、`APScheduler` 定時拉取）與時間線同步徽章 | 已上線 |
| **M12.1** | ✅ 完成 (`v0.6.1`) | **時間感修復、時間軸過濾與架構減壓** | ① 拆出 `scheduler/timeline.py`（`service.py` 降至 184 行）與 `google/pull_helpers.py`<br>② 修復 `BUG-006`（單日日曆查詢相容 10 碼全天/時間戳/`remind_at`）<br>③ 修復 `BUG-007`（待辦/全天計 `0` 分鐘消除假 1439 分鐘）<br>④ 修復 `BUG-008`（UTC 牆鐘番茄鐘、即時狀態注入、`get_pomodoro_status` 與歷史 `[MM/DD HH:MM]` 當地時間戳）<br>⑤ 修復 `BUG-009`（待辦清單嚴格過濾 `todo`/`reminder`，過去日曆行程拉回自動標記 `done`） | 80/80 pytest 全過 |
| **M11B** *(選配)* | ⏸️ 視需求啟用 | **選配 `sqlite-vec` 語意記憶** | 獨立於 `requirements-optional.txt`，零本地 PyTorch（純 `httpx` 呼叫 `/embeddings`），與 FTS5 混合檢索 | 日後有需要再補 |
| **M13** *(選配)* | ⏸️ 視需求啟用 | **前端 `react-i18next` 多語系** | 前端抽離 `en.json` + `zh-TW.json` 與語系切換鈕 | 開源公開前再補 |

## 2. 日後維護與 Phase 2B 預留提醒

1. **逼近 300 行紅線的 2 份觀察名單**：目前全專案零超標（`scheduler/service.py` 已順利減壓至 184 行），僅餘 `backend/app/channels/discord/manager.py`（299 行）與 `frontend/src/components/settings/GoogleSyncPanel.tsx`（296 行）貼近上限；日後若需修改這兩檔，請先優先拆出子模組再動手。
2. **下一大階段（Phase 2B）**：實體 HoloCubic（68×46mm, Lua + LVGL）到貨後，直接對接已驗證完成的 `/ws/cubic` 四態協議即可無痛落地。