# W.A.S.A.T. Phase 2A 執行順序評估與 Milestone 拆解

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 OpenClaw 對話**」與「單檔 ≤ 300 行」紀律，並依難度做模型分流（M12 雙向同步與防迴圈狀態機使用 `gemini-4-argon`，M11B 使用 `gemini-4-hydrogen`）。
> **最新進度**：`M7 (✅) → M8/8.1 (✅ v0.2.0) → M9/9.1 (✅) → M10/10.1 (✅ v0.4.0) → M11A (✅ v0.5.0) → M11.1 (短期記憶修復) → M12（Google 雙向同步 ＋ Agent 任務全控，🚀）→ M11B（選配 sqlite-vec）→ (選配 M13 i18n)`

## 1. 定案執行順序與狀態總覽（Milestone 7 – 12）

| 階段 | 狀態 | 對應項目 | 核心產出範圍（單一垂直切片） | 推薦模型 | 預估花費 |
| :--- | :---: | :--- | :--- | :---: | :---: |
| **M7** | ✅ 完成 | **習慣追蹤熱力圖** | `habits/`、`HabitsPage` 純 SVG 熱力圖與 Streak、打卡推播 Cubic | — | 已完成 |
| **M8 / 8.1** | ✅ 完成 (`v0.2.0`) | **主動陪伴 ＋ 標籤與 L1 管理** | `proactive/`、功能開關、人設 CRUD、Markdown 聊天室、Firefly 分類/Tags/Cash Account、L1 行內編輯刪除 | — | 已完成 |
| **M9 / 9.1** | ✅ 完成 | **Discord Bot ＋ 實測強化** | `channels/discord/`（6 顆零 Token 指令含 `/help`、即時開關、HITL 按鈕）、單輪多筆草稿與隔離、幣別繼承、習慣 `end_date` 與 `create_habit` | — | 已完成 |
| **M10 / 10.1** | ✅ 完成 (`v0.4.0`) | **提醒人設聯動 ＋ Google 單向推送** | 排程到點提醒人設化推播全通道、`integrations/google/`（純 `httpx` OAuth ＋ Calendar Event / Tasks 單向推送）、新對話與 OAuth Secret 防呆修復 | — | 已完成 |
| **M11A** | ✅ 完成 (`v0.5.0`) | **週目標習慣 ＋ 可選日記 ＋ 月報** | Agent 自動觸發 Google 推送、可勾選隱藏教學提示、週目標習慣（ISO 週連勝）、內嵌日記模組、月度自動總結報表（含 1 號 09:00 ＋ 晚開自動補跑） | — | 已完成 |
| **M11.1** | 🔧 緊急修復 | **短期記憶視窗修復** | 修正對話歷史 `DESC -> reversed` 滑動視窗與孤兒 `tool` 邊界保護（見 `M11_1_MEMORY_HOTFIX_PROMPT.md`） | `gemini-3.8-flash` | ~20–40 |
| **M12** | 🚀 下一步 | **Google 雙向同步 ＋ Agent 任務全控 ＋ 跨通道通知消音** | ① 修復跨通道回覆後 Web Toast 切頁重彈（`UserRepliedEvent` + TTL 歸位 + 前端 `dismissedNotifyTimestamp`）<br>② Agent 補齊 `update_schedule`、`complete_schedule`（勾選完成）與 `delete_schedule` 工具，直接操控 Google Calendar & Tasks<br>③ `integrations/google/` 升級雙向增量拉取（`syncToken`/`410` 重置、`updatedMin`、`external_etag`、`emit_event=False` 防迴圈、`APScheduler` 定時拉取）與時間線同步徽章 | `gemini-4-argon` | ~250–350 |
| **M11B** | ⏳ 待辦 | **選配 `sqlite-vec` 語意記憶** | 獨立於 `requirements-optional.txt`，零本地 PyTorch（純 `httpx` 呼叫 `/embeddings`），與 FTS5 混合檢索，未安裝平滑降級 | `gemini-4-hydrogen` | ~150–250 |
| *(選配 M13)* | ⏸️ 視額度 | *(前端 `react-i18next` 多語系)* | 前端抽離 `en.json` + `zh-TW.json` 與語系切換鈕（**額度夠再做**） | `gemini-3.8-flash` | ~400–600 |

## 2. 介面精簡與工程守則

1. **頂部導覽列維持 5 格不膨脹**：日記透過 `AgentPage` 左側切換、月報收在 `TimelinePage` 子分頁、Google 雙向控制收在既有 `GoogleSyncPanel` 子元件。
2. **嚴守單檔 <= 300 行紅線**：`GoogleSyncPanel.tsx`（288 行）與 `agent/tools.py` 已接近上限，M12 新增邏輯必須分別放入 `GoogleSyncConfigFields.tsx` / `GoogleSyncActions.tsx` 與獨立的 `backend/app/agent/schedule_tools.py`、`backend/app/integrations/google/{pull_service.py, scheduler.py}`。