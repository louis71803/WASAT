# W.A.S.A.T. Bug & UX Issue Tracker (`BUG.md`)

> **最後更新**：2026-12-17（`Milestone 13C` / `v0.9.5` 完成，`BUG-012` ～ `BUG-015` 全數結案）  
> **目前待修目標階段**：無（已清空）

---

## 一、待修清單

> 目前無待修項目 ✨

---

## 二、歷史已修復封存（已結案）

| ID | 問題摘要 | 狀態 |
| :--- | :--- | :---: |
| **BUG-001 ~ 005** | Port 8000 串線、會話封存刪除、30 天視窗、人設 Modal、輸入換行 | `[x] Resolved (v0.1.1)` |
| **BUG-006** | 查詢單日日曆漏掉多筆行程／任務 | `[x] Resolved (v0.6.1)` |
| **BUG-007** | 全天任務在時間軸誤算為 `00:00 · 1439 分鐘` | `[x] Resolved (v0.6.1)` |
| **BUG-008** | 番茄鐘漂移與對話缺乏時間感 | `[x] Resolved (v0.6.1)` |
| **BUG-009** | 過去 Google 日曆行程混入待辦清單 | `[x] Resolved (v0.6.1)` |
| **M13A 順修** | `[MM/DD HH:MM]` 時間戳回音 & HoloCubic 待機 `NEXT` 卡在過期「天文社星趴」 | `[x] Resolved (M13A)` |
| **BUG-010** | Agent 記帳帳戶名稱誤帶 `(TWD)` 幣別後綴導致白名單報錯與鎖卡（`finance/drafts.py` 自動剝離正規化、`persona.py` 帳戶分隔格式、`tools.py`/`views.py` 通道中性提示） | `[x] Resolved (v0.8.1)` |
| **BUG-011** | 21:07 仍反覆提醒已過期「晚上 19:00 打羽球」（M13A 已修時間戳主因，v0.8.1 於 `persona.py` 補齊時間核對鐵律與防複讀鐵律） | `[x] Resolved (v0.8.1)` |
| **BUG-012** | 空白新對話撈出跨會話殭屍草稿與重複疊卡（`AgentPage.tsx` `activeConvId === null` 直接清空；`finance/drafts.py`＋`draft_helpers.py` 過濾封存會話／逾 24h 草稿並於同會話重開時自動取消舊重複或無效草稿） | `[x] Resolved (v0.9.5)` |
| **BUG-013** | 多輪對話後分段氣泡退化為單則長文（`agent/bubbles.py` 新增程式碼塊／清單／表格安全之 `\n\n` 段落備援切分；`agent/history.py` 對近 3 則 `assistant` 保留 `|||` 格式防上下文模仿退化） | `[x] Resolved (v0.9.5)` |
| **BUG-014** | 前端「通知中心」抽屜受 Navbar `backdrop-blur` 層疊上下文影響透明破版與剪裁錯位（`NotificationDrawer.tsx` 改採 `createPortal(..., document.body)` 頂層渲染與 `Esc` 關閉） | `[x] Resolved (v0.9.5)` |
| **BUG-015** | 右側窄欄編輯相處策略／人物／L1 畫像僅有單行輸入框不易編輯（新增 `MemoryEditModal.tsx` `createPortal` 多行彈窗並套用至 `MemoryEntitiesSection`、`MemoryPeopleList` 與 `ProfileFactCard`） | `[x] Resolved (v0.9.5)` |
