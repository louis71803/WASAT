# W.A.S.A.T. Phase 2A 執行順序評估與 Milestone 拆解

> **評估基準**：嚴格維持「**1 個 Milestone ＝ 1 個全新 OpenClaw 對話**」與「單檔 ≤ 300 行」紀律，並依難度做模型分流（M11A / M11B 用 `gemini-4-hydrogen`，M12 雙向同步用 `gemini-4-argon`）。
> **最新進度**：`M7 (✅) → M8/8.1 (✅ v0.2.0) → M9/9.1 (✅) → M10/10.1 (✅ v0.4.0) → M11A（週習慣＋日記＋月報，🚀）→ M12（Google 雙向）→ M11B（選配 sqlite-vec）→ (選配 M13 i18n)`

## 1. 定案執行順序與狀態總覽（Milestone 7 – 12）

| 階段 | 狀態 | 對應項目 | 核心產出範圍（單一垂直切片） | 推薦模型 | 預估花費 |
| :--- | :---: | :--- | :--- | :---: | :---: |
| **M7** | ✅ 完成 | **習慣追蹤熱力圖** | `habits/`、`HabitsPage` 純 SVG 熱力圖與 Streak、打卡推播 Cubic | — | 已完成 |
| **M8 / 8.1** | ✅ 完成 (`v0.2.0`) | **主動陪伴 ＋ 標籤與 L1 管理** | `proactive/`、功能開關、人設 CRUD、Markdown 聊天室、Firefly 分類/Tags/Cash Account、L1 行內編輯刪除 | — | 已完成 |
| **M9 / 9.1** | ✅ 完成 | **Discord Bot ＋ 實測強化** | `channels/discord/`（6 顆零 Token 指令含 `/help`、即時開關、HITL 按鈕）、單輪多筆草稿與隔離、幣別繼承、習慣 `end_date` 與 `create_habit` | — | 已完成 |
| **M10 / 10.1** | ✅ 完成 (`v0.4.0`) | **提醒人設聯動 ＋ Google 單向推送** | 排程到點提醒人設化推播全通道、`integrations/google/`（純 `httpx` OAuth ＋ Calendar Event / Tasks 單向推送）、新對話與 OAuth Secret 防呆修復 | — | 已完成 |
| **M11A** | 🚀 下一步 | **週目標習慣 ＋ 可選日記 ＋ 月報（＋ 2 項快修）** | ① 修復 Agent 建立排程/習慣自動觸發 Google 推送 ＋ 設定頁可隱藏教學提示與 `/help` 文案<br>② `habits/` 支援每週彈性目標（ISO 週連勝與獨立統計）<br>③ `diary/` 可選日記模組（內嵌於 `AgentPage` 左側與歷史會話切換）<br>④ `reports/` 月度自動總結報表（內嵌於 `TimelinePage` 子分頁，每月 1 號 09:00 ＋ Docker 晚開自動補跑） | `gemini-4-hydrogen` | ~250–350 |
| **M12** | ⏳ 待辦 | **Google 雙向同步** | `APScheduler` 定時增量拉取（`syncToken` / `updatedMin`）、`external_etag` 變更比對、防同步迴圈與手動「立即雙向同步」 | `gemini-4-argon` | ~250–350 |
| **M11B** | ⏳ 待辦 | **選配 `sqlite-vec` 語意記憶** | 獨立於 `requirements-optional.txt`，零本地 PyTorch（純 `httpx` 呼叫 `/embeddings`），與 FTS5 混合檢索，未安裝平滑降級 | `gemini-4-hydrogen` | ~150–250 |
| *(選配 M13)* | ⏸️ 視額度 | *(前端 `react-i18next` 多語系)* | 前端抽離 `en.json` + `zh-TW.json` 與語系切換鈕（**額度夠再做**） | `gemini-3.8-flash` | ~400–600 |

## 2. 介面精簡與工程守則

1. **頂部導覽列維持 5 格不膨脹**：日記透過 `AgentPage` 左側「對話／日記」切換進入，月報收在 `TimelinePage` 統計子分頁。
2. **嚴守單檔 <= 300 行紅線**：`AgentPage.tsx` 與 `TimelinePage.tsx` 皆已接近 250–290 行，日記（`components/diary/`）與月報（`components/reports/`）必須拆成獨立子元件掛載，嚴禁把邏輯硬塞進頁面檔。