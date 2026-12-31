# 新手聚光燈引導、跨頁互動沙盒示範與邊框小精靈聯動手冊

> **文件定位**：本手冊記錄 W.A.S.A.T.（`v0.22.1` / Milestone `15G-4.2` 及後續精修）前端 **Spotlight 新手引導**、**四幕零寫入跨頁互動沙盒示範**、**邊框小精靈（Mascot）跳躍聯動**，以及**全站 `z-index` 層級契約**的最新真實架構、完整踩坑日誌與未來擴充指南。
>
> **適用對象**：專案維護者與後續協作開發者（含 AI 協作開新對話快速上手）。
>
> **保護檔提示**：`frontend/src/components/common/IkiAvatarCanvas.tsx`（`249` 行）與 `frontend/src/index.css`（`297` 行）皆為嚴格零變動保護檔；所有新手引導專用動畫一律放在 `frontend/src/styles/onboarding.css`。

---

## 1. 系統定位與模組檔案地圖（Module & File Map）

### 1.1 核心架構分工

整個引導體驗由三條互相解耦、透過 Zustand store 與 `data-*` 屬性協作的管線組成：

1. **Spotlight 新手引導（分頁情境式導覽）**：根據 `activeTab` 與 `localStorage` 持久化狀態，自動導覽各分頁的核心功能大框；以單一 SVG `<mask>` 圓角挖空暗幕配合真磨砂玻璃卡片與雙模捲動鎖定。
2. **四幕互動沙盒示範（Zero-Write Interactive Demo）**：透過純記憶體 **Derived Overlay（衍生覆蓋層）** 與負數 ID（`-9000`～`-9201`），在不寫入 SQLite、不呼叫真實 LLM / Firefly / Google 的前提下，跨頁演出「對話打字與工具回執 → 習慣打卡與熱力圖慶祝 → 番茄鐘倒數與頭像綠環 → 分拍無痕清空並交棒至設定頁」。
3. **邊框小精靈聯動（Mascot Companion）**：全程以常駐 Portal 掛載於 `document.body`，在引導／示範期間提升至 `z-[48]` 站上對話卡頂緣巡邏，並於卡片切換時以 `0.78s` 拋物線弧度跳往下一張卡片。

### 1.2 相關檔案地圖與確切行數

| 模組分類 | 相對路徑 | 行數 | 職責說明 |
| :--- | :--- | ---: | :--- |
| **引導狀態** | `frontend/src/stores/useOnboardingStore.ts` | 197 | 持久化 `{ active, dismissedAll, completedPages }`；提供分頁獨立完成、跨頁續接、`focusPageStep`、`getNextIncompletePage` |
| **沙盒狀態** | `frontend/src/stores/useOnboardingDemoStore.ts` | 94 | 純記憶體 Demo Store（不存 `localStorage`）；維護幕次、文案、雙目標焦點、假訊息／習慣／番茄鐘／時間軸狀態 |
| **沙盒合併純函式** | `frontend/src/stores/onboardingDemoHelpers.ts` | 189 | 定義負數 ID 與純合併 helper（`mergeDemoConversation`、`mergeDemoHabits`、`mergeDemoHeatmap`、`mergeDemoTimeline`、`toActivePomodoroState`） |
| **引導文案與設定展開** | `frontend/src/components/onboarding/tourSteps.ts` | 207 | 全 5 頁完整大框步驟定義（`TOUR_STEPS_BY_PAGE`）與 `getActiveAutoExpandSection()` |
| **聚光燈總協調器** | `frontend/src/components/onboarding/SpotlightTour.tsx` | 196 | Portal 渲染 SVG 圓角遮罩暗幕、透明點擊攔截板、雙框橘邊、引導卡與示範卡；維護 `lastDemoBoxRef` 防第 4 幕瞬跳 |
| **聚光燈引導卡** | `frontend/src/components/onboarding/SpotlightCard.tsx` | 212 | 真磨砂玻璃小卡、可收摺成單行迷你導覽條、跨頁續逛按鈕、掛載 `data-mascot-rail="tour-card"` 與目標座標 |
| **示範對話卡** | `frontend/src/components/onboarding/DemoControlBar.tsx` | 108 | 緊貼亮框中心旁的磨砂示範控制卡（`互動示範`、`第 X/4 幕`、暫停／繼續、下一幕、結束並設定）；掛載 `data-mascot-rail="demo-card"` |
| **幾何量測與捲動鎖定** | `frontend/src/components/onboarding/useSpotlightGeometry.ts` | 286 | `rAF` + `ResizeObserver` 零延遲追蹤、雙目標量測、對話舞台頭像聯集、`cardBox` 落點預判、雙模捲動鎖定、`document.body` 直接子節點 Modal 自動暫隱偵測 |
| **定位與遮罩純函式** | `frontend/src/components/onboarding/spotlightDom.ts` | 180 | `buildSpotlightMaskUrl()`（SVG `<mask>` 圓角挖空）、`computeCardStyle()`、`computeDemoCardStyle()`、`detectBlockingModal()`、`canScrollInsideTarget()` |
| **四幕劇本導演** | `frontend/src/components/onboarding/useDemoDirector.ts` | 287 | 可暫停／跳幕／中斷的四幕播放狀態機、5 秒緩衝倒數、2.5D 表情與動作 Cue 編排、三拍無痕清空 |
| **沙盒假資料工廠** | `frontend/src/components/onboarding/demoScriptPayloads.ts` | 88 | 示範台詞、分段氣泡、工具回執、番茄鐘影格、`pickDemoExpression()`（跨 Castor / Pollux / 自訂角色容錯選表情） |
| **交棒協程** | `frontend/src/components/onboarding/demoHandoff.ts` | 83 | `runDemoSettingsHandoff()`：解除暫停、分幀卸除示範資料、切頁並等待 `settings-llm-provider` 掛載＋雙 `rAF` 後無縫交棒 |
| **引導專用樣式** | `frontend/src/styles/onboarding.css` | 40 | 橘框呼吸光暈與卡片進場微動畫（支援 `prefers-reduced-motion`；獨立於 `index.css`） |
| **小精靈常駐覆蓋層** | `frontend/src/components/mascot/MascotOverlay.tsx` | 95 | 全程常駐 `createPortal(..., document.body)`，引導／示範期間切換 `z-[48]` 並傳入 `guideMode` |
| **小精靈軌道系統** | `frontend/src/components/mascot/mascotRails.ts` | 167 | 優先鎖定 `demo-card` / `tour-card` 軌道並讀取目標落點座標 `data-demo-target-x/y` |
| **小精靈物理模擬** | `frontend/src/components/mascot/mascotTick.ts` | 179 | 支援可調 `hopDuration` 的緩進緩出拋物線跳躍（最高 `78px` 弧線） |
| **小精靈控制器** | `frontend/src/components/mascot/useMascotController.ts` | 249 | 單幀 `rAF` 驅動、`guideMode` 空窗期原地穩住、跳躍中 `< 18px` 抖動過濾、`0.78s` 滑順弧線跳往新卡 |
| **全域掛載點** | `frontend/src/App.tsx` | 258 | 評估首次引導、串接 `useDemoDirector`、放行示範期間 `/habits`、掛載 `SpotlightTour` 與 `MascotOverlay` |
| **綠環覆蓋 Hook** | `frontend/src/hooks/useActivePomodoro.ts` | 102 | Demo 期間優先輸出 `demoPomodoro` 狀態，即時驅動 `<PomodoroAvatarRing />` 鼠尾草綠進度環 |
| **同步防護 Hook** | `frontend/src/components/agent/useAgentExternalSync.ts` | 94 | 支援 `disabled` 開關，Demo 期間暫停 12 秒背景輪詢／焦點重拉／Cubic 推播覆寫 |
| **手風琴同步與預載** | `frontend/src/components/settings/SettingsAccordionItem.tsx` | 139 | `forceOpen` 首幀同步展開；`keepMounted` 於收合狀態延後 `950ms` 背景預載（避免進入設定頁時 WebGL2 阻塞動畫） |
| **重播入口列** | `frontend/src/components/settings/SettingsAppearanceBar.tsx` | 186 | 提供 `🧭 新手引導` 與 `✨ 互動示範` 隨時重播入口 |
| **頭像按鈕錨點** | `frontend/src/components/layout/CompanionAvatarButton.tsx` | 218 | 掛載 `data-tour-id="sidebar-avatar-dock"` 供第 2、3 幕雙點聚光 |
| **其他預先減壓拆分檔** | `HabitAppearanceFields.tsx` (73) / `HabitFormModal.tsx` (256) / `useBrowserPresenceHeartbeat.ts` (64) / `useAgentBootstrap.ts` (119) / `PomodoroControllerCard.tsx` (129) | — | 將原逼近 300 行之檔案拆分至安全水位；其中 `HabitFormModal.tsx` 已補上 `createPortal(..., document.body)` 並升至 `z-[60]` |

---

## 2. 最新完整流程與狀態機（Actual Flows）

### A. 分頁情境式聚光燈引導（Spotlight Tour）

#### 1. 觸發、持久化與分頁獨立完成機制

- **儲存鍵名**：`localStorage["wasat_onboarding_v1"]`
- **持久化結構**：`{ active: boolean, dismissedAll: boolean, completedPages: Record<string, boolean> }`
- **首次評估（`evaluateInitialOnboarding(providerCount)`）**：
  - 由 `App.tsx` 啟動時呼叫 `settingsApi.listProviders()` 並排除「未填 API Key 且仍指向預設 `https://api.openai.com/v1` 的 `Default Provider`」後計算真實 `configured` 數量。
  - 若 `dismissedAll === true` 或全部 5 頁皆已完成 → `active = false`。
  - 若 `state.active === true`（例如剛存好第一把 API Key 後重整頁面或跨頁切換）→ **維持 `active = true`**，不會因新增了供應商就把未看過的分頁引導關掉。
  - 首次使用且 `providerCount === 0` → 自動將 `active` 設為 `true` 並持久化。
- **操作語意（分頁完全獨立）**：
  - **「完成本頁 ✓」／「略過本頁」／右上角 `✕`**：皆只標記 `completedPages[currentPage] = true`；**維持 `active = true`**，使用者之後切到還沒看過的分頁時仍會自動引導。唯有 5 頁全完成時才自動收斂 `active = false`。
  - **「完成並逛{下個未看分頁} →」**：每頁最後一步若還有未完成分頁（若停用習慣功能則跳過 `habits`），主按鈕會直接提供跨頁續逛捷徑。
  - **「不再顯示」**：唯一會寫入 `dismissedAll = true, active = false` 的永久關閉入口。
  - **總覽第 1 步「前往設定 →」**：設有 `keepPageIncomplete: true`，切去設定頁時**不會**作廢總覽頁剩餘步驟，回到總覽仍可繼續瀏覽財務、快速記帳、近期交易與待辦清單。
  - **隨時重播**：`SettingsAppearanceBar.tsx` 的「新手引導」按鈕會呼叫 `startTour("settings")`，清空 `completedPages` 與 `dismissedAll` 並重新啟用 `active = true`。

#### 2. 容錯定位（不因載入慢靜默吃掉整頁）

- 當目標 `[data-tour-id]` 尚未掛載或尺寸為 `0` 時，`useSpotlightGeometry` 每 **`120ms` 重試最多 `16` 次（約 `1.92s`）**，等待頁面 API 載入與手風琴展開完成。
- 唯有重試期滿仍找不到時，才嘗試往後尋找**同頁下一個可見步驟**並 `jumpToStep(idx)`；若整頁無任何可用步驟（例如窄螢幕收起側欄或停在非目標子分頁），則設 `pausedMissingPage = activeTab` 暫停顯示——**絕不把整頁靜默標記為已完成**。

#### 3. 全站 `data-tour-id` 覆蓋總表（共 27 個唯一錨點，涵蓋 5 大分頁＋側欄）

| 頁面 | `data-tour-id` | 對應大框功能 | 掛載檔案 | 備註 |
| :--- | :--- | :--- | :--- | :--- |
| **側欄（共用）** | `sidebar-settings` | 左下角「設定」入口 | `frontend/src/components/layout/Sidebar.tsx` | 總覽第 1 步目標 |
| **側欄（共用）** | `sidebar-avatar-dock` | 左下角 2.5D 夥伴頭像＋綠環 | `frontend/src/components/layout/CompanionAvatarButton.tsx` | 互動示範第 2、3 幕副亮框（正圓鏤空） |
| **1. 總覽頁** | `dashboard-finance` | 本月財務總覽（三視圖與預算 KPI） | `frontend/src/pages/DashboardPage.tsx` | — |
| **1. 總覽頁** | `dashboard-quick-expense` | 快速手動記帳 | `frontend/src/components/finance/QuickExpenseForm.tsx` | 經 `WarmInteractiveCard` `dataTourId` |
| **1. 總覽頁** | `dashboard-recent-tx` | 近期交易與錯帳刪除 | `frontend/src/components/finance/RecentTransactionsCard.tsx` | 經 `WarmInteractiveCard` `dataTourId` |
| **1. 總覽頁** | `dashboard-cubic` | HoloCubic 桌面終端模擬器 | `frontend/src/pages/DashboardPage.tsx` | — |
| **1. 總覽頁** | `dashboard-todos` | 待辦日程清單 | `frontend/src/components/dashboard/DashboardTodoCard.tsx` | 經 `WarmInteractiveCard` `dataTourId` |
| **2. 系統設定頁** | `settings-llm-provider` | 步驟 1：供應商連線與 API 金鑰 | `frontend/src/pages/SettingsPage.tsx` | `autoExpandSection: "providers"`；含示範按鈕 |
| **2. 系統設定頁** | `settings-model-roles` | 步驟 2：五角色模型與白話小書指南 | `frontend/src/components/settings/ModelRoleAssignmentCard.tsx` | — |
| **2. 系統設定頁** | `settings-appearance-bar` | 步驟 3：外觀主題、小精靈與重播列 | `frontend/src/components/settings/SettingsAppearanceBar.tsx` | — |
| **2. 系統設定頁** | `settings-companion` | 步驟 4：個人稱呼與 2.5D 夥伴預覽 | `frontend/src/components/settings/ExternalIntegrationsSection.tsx` | `autoExpandSection: "companion"`；啟用 `keepMounted` 延後預載 |
| **2. 系統設定頁** | `settings-external-integrations` | 步驟 5：外部整合群組（Firefly/Discord/Google/連網/貼圖） | `frontend/src/components/settings/ExternalIntegrationsSection.tsx` | — |
| **2. 系統設定頁** | `settings-backup` | 步驟 6：本機熱備份與每日快照還原 | `frontend/src/components/settings/ExternalIntegrationsSection.tsx` | `autoExpandSection: "backup"` |
| **3. 對話與日記頁** | `agent-left-sidebar` | 左側會話／日記切換與 L2 統一搜尋欄 | `ConversationSidebar.tsx` / `DiarySidebar.tsx` | 雙模式皆已掛載 |
| **3. 對話與日記頁** | `agent-main-stage` | 中間對話主區／手寫日記工作區 | `AgentChatArea.tsx` / `DiaryWorkspace.tsx` | 雙模式皆已掛載 |
| **3. 對話與日記頁** | `agent-chat-input` | 多模態對話輸入框（貼圖／PDF／引用） | `frontend/src/components/agent/AgentChatInput.tsx` | 僅對話模式存在 |
| **3. 對話與日記頁** | `agent-right-panel` | 右側 L1 畫像／做夢／人設面板 | `frontend/src/components/agent/AgentMemoryPanel.tsx` | 雙模式共用；引導卡貼左緣 |
| **4. 時間線頁** | `timeline-toolbar` | 模式切換與日／週／月工具列 | `frontend/src/pages/TimelinePage.tsx` | — |
| **4. 時間線頁** | `timeline-kpis` | 總事件數／完成事件／專注時數 KPI | `frontend/src/pages/TimelinePage.tsx` | — |
| **4. 時間線頁** | `timeline-charts` | 分類耗時圓餅圖與柱狀圖 | `frontend/src/components/charts/TimelineCharts.tsx` | — |
| **4. 時間線頁** | `timeline-pomodoro` | 專注番茄鐘控制器 | `frontend/src/components/scheduler/PomodoroControllerCard.tsx` | 經 `WarmInteractiveCard` `dataTourId` |
| **4. 時間線頁** | `timeline-events` | 日程事件時間軸 | `frontend/src/pages/TimelinePage.tsx` | — |
| **4. 時間線頁** | `timeline-todos` | 待辦清單（Todos） | `frontend/src/components/scheduler/TimelineTodoList.tsx` | 經 `WarmInteractiveCard` `dataTourId` |
| **5. 習慣追蹤頁** | `habits-create-btn` | `+ 新增習慣` 按鈕 | `frontend/src/pages/HabitsPage.tsx` | — |
| **5. 習慣追蹤頁** | `habits-stats` | 頂部 4 張習慣統計 KPI 卡 | `frontend/src/components/habits/HabitStatsGrid.tsx` | — |
| **5. 習慣追蹤頁** | `habits-heatmap` | 年度 365 天習慣熱力圖 | `frontend/src/pages/HabitsPage.tsx` | — |
| **5. 習慣追蹤頁** | `habits-list` | 追蹤中習慣卡片列表區 | `frontend/src/pages/HabitsPage.tsx` | — |

#### 4. 聚光燈視覺、雙模捲動鎖定與智慧停靠

- **單一 SVG `<mask>` 圓角挖空暗幕（`z-[44]`）**：
  - 使用 `buildSpotlightMaskUrl(vw, vh, activeBoxes)` 動態產生內嵌 SVG Mask（普通區塊 `rx = 16px`，`sidebar-avatar-dock` 為正圓 `rx = width / 2`），搭配 `bg-[#151311]/[0.46] dark:bg-black/[0.62] backdrop-blur-[2px]`。
  - 外圍另有 4 塊透明 `pointer-events-auto` 攔截板（框外防誤觸，鏤空框內 100% 原生可點擊、可打字、可開選單與小書）。
  - 高亮橘框（`z-[45]`）採用 `box-border border-2` 並與 SVG Mask 共享同一組 `(top, left, width, height, radius)`，做到 **0.0px 圓角重合**，且捲動期間不套用 CSS 補間（`0ms` 透過 `rAF` 同步緊貼）。
- **真磨砂玻璃引導卡（`SpotlightCard` / `DemoControlBar`）**：
  - 淺色 `bg-[#FFFDF9]/[0.72]`、深色 `dark:bg-[#231F1C]/[0.78]`，`backdrop-blur-2xl backdrop-saturate-150`，搭配內高光邊線 `inset_0_1px_0_rgba(255,255,255,0.68)` 與暖陶橘邊框。
  - 卡片位置統一回傳 `{ top, left }`（絕不混用 `top` 與 `bottom`），搭配 `transition-[top,left] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)]` 柔順滑移。
- **一般框 vs. 超高大框（`rect.height > vh - 180px`）雙模策略**：
  - **模式 A（一般高度框）**：若框體超出視窗，平滑捲動至畫面垂直中央並以 `cardBox` 預判落點；到位後透過 non-passive `wheel` / `touchmove` 與特定 `keydown`（`PageUp`/`PageDown`/`Home`/`End`/`Space`，放行輸入框）鎖定外層 `window` 捲動（**不改 `body { overflow: hidden }`，避免 Windows 隱藏捲軸水平跳動 `6px`**）。若滾輪目標位於框內可捲動清單（`overflow-y: auto|scroll`）且尚未滾到底，自動放行框內捲動。
  - **模式 B（超高大框）**：對齊大框頂部（`top - 24px`），不鎖死外層捲動，僅限制在 `[docTop - 32, docBottom - vh + 96]` 區間內滑動，確保設定頁展開後仍能順暢滑到底部按「儲存」。
  - **智慧停靠避讓**：
    - `isTall` 時**優先檢查水平兩側**：右側高欄（如 `agent-right-panel`）垂直置中緊貼左側；左側高欄（如 `agent-left-sidebar`）緊貼右側；唯有滿寬超高大框（如設定頁手風琴）才固定停靠左下角（側欄右緣 `+16px`），徹底避開所有右下角「測試／儲存」主按鈕。
    - `SpotlightCard` 右上角提供 **`—` 摺疊鈕**，可收合為左下角單行迷你導覽條。
- **Modal 開啟自動暫隱**：
  - `useSpotlightGeometry` 以 `MutationObserver` 僅監聽 **`document.body` 直接子節點 `{ childList: true, subtree: false }`**。
  - 只要排除自身 `data-spotlight-portal="true"` 後偵測到 `[aria-modal="true"]` 或 `.fixed.inset-0` 遮罩，立即設 `hasBlockingModal = true`，暫隱暗幕與引導卡並暫時解除捲動鎖定；關閉彈窗後無縫恢復。

---

### B. 跨頁零寫入互動沙盒示範（Interactive Demo Sandbox）

#### 1. Derived Overlay 與負數 ID 原理

- **絕不寫入後端、絕不汙染真實狀態**：`useOnboardingDemoStore` 僅存在於記憶體（不寫 `localStorage`），所有虛擬物件統一使用負數 ID：
  - `-9000`：虛擬會話容器（僅當使用者原本無 active 會話時建立）
  - `-9001`：示範使用者訊息
  - `-9002`：示範夥伴回覆（帶 `bubbles` 與真實 `tool_receipts`）
  - `-9101`：示範習慣卡與打卡紀錄 ID
  - `-9200`：示範番茄鐘 Session ID
  - `-9201`：示範時間軸專注完成紀錄 ID
- 各頁面保留後端抓回的原始 `useState` 原封不動，僅以 `useMemo` 計算投影結果（例如 `effectiveConv = demoActive ? mergeDemoConversation(activeConv, demoMessages) : activeConv`）。即使真實 `heatmap` 是全空的，`mergeDemoHeatmap` 也會先生成 365 天暖色空白基底再點亮今日方格。

#### 2. 最新四幕完整劇本與時間軸

```text
[啟動入口] 總覽/設定頁步驟 1「✨ 先看 30 秒互動示範」或設定頁外觀列「✨ 互動示範」
   │
   ▼
[第 1 幕 · /agent 對話頁]（若角色包已載入則暫時展開 2.5D 對話舞台，結束自動還原偏好）
   ├─ 0.6s   聚焦 agent-chat-input（自動聯集 88px 2.5D 舞台頭像，絕不切臉模糊）
   ├─ 逐字   每字 45ms 打出運動後建習慣＋開番茄鐘需求
   │         2.5D 表情：smile / playful + Tilt + Listening
   ├─ 0.5s   停頓送出
   ├─ 1.3s   聚焦 agent-main-stage（聯集頭像）；夥伴思考
   │         2.5D 表情：surprised / smile + Tilt + Thinking
   ├─ 2.2s   分段氣泡回覆 + 真實 <ToolReceiptPills />（建立習慣、啟動番茄鐘）
   │         2.5D 表情：fang_happy / laugh / smile + Bounce + sparkle
   │         ★ 同時點亮 demoPomodoro(1500s) → 頭像外緣同步亮起番茄鐘綠環
   └─ 5.0s   緩衝倒數（5s → 1s）前往習慣追蹤頁
   │
   ▼
[第 2 幕 · /habits 習慣追蹤頁]（即使 featureHabitsEnabled=false 也暫時放行渲染）
   ├─ 1.8s   雙點聚焦 habits-list + sidebar-avatar-dock（正圓）
   │         置頂出現示範習慣卡（-9101，0/1）；番茄鐘維持 1380s 綠環持續亮起
   ├─ 2.8s   自動演出 +1 打卡 → 進度條滿格、連勝 +1
   │         呼叫 triggerLifeEvent("habit") → 2.5D 夥伴與卡片上小精靈同步慶祝
   ├─ 切換   雙點聚焦 habits-heatmap + sidebar-avatar-dock
   │         年度 365 天熱力圖今日方格即時點亮（level 4）
   └─ 5.0s   緩衝倒數（5s → 1s）前往時間線頁
   │
   ▼
[第 3 幕 · /timeline 時間線頁]（強制切 timelineSubTab = "timeline"）
   ├─ 7×0.85s 雙點同時聚焦 timeline-pomodoro + sidebar-avatar-dock（正圓）
   │          倒數影格：1500 → 1260 → 1020 → 780 → 540 → 300 → 90s
   │          2.5D 表情：wink / smile + Tilt + sparkle；頭像外緣綠環同步縮減
   ├─ 2.2s   倒數歸零 → demoFocusBonusMin +25、寫入 -9201 示範專注紀錄
   │         雙點切換 timeline-kpis + sidebar-avatar-dock（專注時數 KPI +0.4h、圖表亮起）
   │         2.5D 表情：starry / laugh / smile + Bounce + heart
   ├─ 切換   雙點切換 timeline-events + sidebar-avatar-dock
   └─ 5.0s   緩衝倒數（5s → 1s）前往系統設定頁
   │
   ▼
[第 4 幕 · 三拍無痕清空 ＋ 零縫交棒 → /settings]
   ├─ 850ms  示範卡原地穩停（lastDemoBoxRef）；清除 demoPomodoro / demoTimelineEvent / bonusMin
   ├─ 950ms  清除 demoHabit / demoHeatmapDate / demoMessages / revealingMessageId
   ├─ 850ms  文案提示「準備前往系統設定，貼上 API Key 即可開始 ✨」
   └─ Handoff（demoHandoff.ts）
       ├─ 解除 paused、清理 typing/thinking、確保剩餘資料清空
       ├─ navigateTab("settings")，輪詢等待 [data-tour-id="settings-llm-provider"] 掛載（上限 1.2s）
       ├─ 雙 requestAnimationFrame 等設定頁完成繪製
       └─ 同一幀執行 focusPageStep("settings", 0) + resetDemoState()
          → DemoControlBar 無縫換成 SpotlightCard 步驟 1，小精靈一次拋物線跳落！
```

- **示範卡定位（`computeDemoCardStyle`）**：與亮框中心對齊貼邊（左下角頭像 → 貼正右垂直置中；右欄番茄鐘 → 貼正左垂直置中；中央高框 → 貼左右側垂直置中；下方輸入框 → 貼正上水平置中；上方 KPI/熱力圖 → 貼正下水平置中），卡片標題膠囊精簡顯示 **`互動示範`**。

#### 3. 7 道防輪詢、防誤寫與生命週期保護開關（Guards）

| # | 位置 | 保護機制 |
| :-: | :--- | :--- |
| 1 | `useAgentExternalSync.ts` | 新增 `disabled: demoActive`，示範期間停用 `12s` 輪詢、視窗 focus/visibility 重拉與 Cubic 通知覆寫 |
| 2 | `AgentChatInput.tsx` & `AgentPage.tsx` | `demoLocked={demoActive}` 讓輸入框 `readOnly`、禁用發送鈕，並短路 `handleKeyDown` 與 `executeSend` |
| 3 | `App.tsx` | `!featureHabitsEnabled && !demoActive` 才踢回首頁；渲染條件改為 `featureHabitsEnabled \|\| demoActive` |
| 4 | `App.tsx` & `useDemoDirector.ts` | 第 1 幕強制切 `agentSubTab = "chat"`；第 3 幕強制切 `timelineSubTab = "timeline"` |
| 5 | `HabitsPage.tsx` | 所有 mutation handler 攔截 `if (id < 0) return;`；點擊虛擬卡 `-9101` 的 `+1 打卡` 改呼叫本地 `triggerDemoHabitCheckin()` |
| 6 | `useActivePomodoro.ts` & `TimelinePage.tsx` | `useActivePomodoro` 在回傳層優先輸出 `demoPomodoro`；`TimelinePage` 在 `demoActive` 時停用 `1s` `getCurrentPomodoro()` 輪詢並鎖定控制器按鈕（`TimelineEventList` 原生忽略 `source_type === "pomodoro"` 點擊） |
| 7 | `useDemoDirector.ts` & `demoHandoff.ts` | `runTokenRef` 遞增即可取消任何進行中的 `sleep`/劇本協程（支援連點防重、按 `Esc`/切頁立即中斷）；`handoff` 開頭先設 `paused: false` 防卡死；卸載與結束時必定復原 `chatStageExpanded`、`setUserTyping(false)`、`setAgentThinking(false)` |

---

### C. 邊框小精靈（Mascot）與引導／示範聯動機制

- **常駐 Portal 不卸載**：`MascotOverlay.tsx` **永遠**透過 `createPortal(..., document.body)` 渲染；平時 `z-[32]`，當 `guideElevated`（`demoActive` 或一般引導顯示中）時僅切換 CSS class 為 `z-[48]`，絕不重建 React 子樹，保護 `simRef` 狀態與飛行中的動畫不中斷。
- **引導卡專屬優先軌道**：`mascotRails.ts` 一旦偵測到 `[data-mascot-rail="demo-card"]` 或 `[data-mascot-rail="tour-card"]`，立即將其設為唯一最高權重軌道，並優先讀取卡片上的 **`data-demo-target-x` / `data-demo-target-y`** 落點屬性，避免在卡片滑行中途追著過期座標跑。
- **單次滑順拋物線跳躍（`0.78s`）**：
  - `mascotTick.ts` 支援可調 `hopDuration` 與 quadratic ease-in-out 弧線（`arcLift` 依距離動態在 `28px`～`78px` 之間）。
  - 當偵測到卡片目標位置變動超過 `28px` 時，觸發 `startHopTo(target, 0.78)`；飛行途中若落點變動 `<= 18px` 則忽略不拉扯。
- **交棒空窗期原地穩住**：當 `guideMode === true` 且場上短暫找不到 `demo-card` / `tour-card`（例如等待設定頁掛載的數幀內），`useMascotController` 直接 `return` 原地等待，絕不誤跳向 `window-bottom`。
- **延後 2.5D 模型預載保住 60fps**：`ExternalIntegrationsSection.tsx` 的「個人與夥伴設定」啟用 `keepMounted`，但 `SettingsAccordionItem.tsx` 在收合狀態下會延後 **`950ms`** 才真正掛載隱藏子元件（若使用者提前手動點開則立刻掛載），確保小精靈完成 `0.78s` 跳躍後才在背景安靜建立 WebGL2 預覽 Context。

---

## 3. 全站 `z-index` 與 Portal 層級契約

> **核心 Stacking Context 鐵律**：`App.tsx` 的主容器 `<div className="relative z-10 flex min-h-screen">` 建立了根層 **`z-10`** 上下文。所有必須壓過側欄、小光靈或聚光燈的彈窗／抽屜／浮動選單，**一律必須使用 `createPortal(..., document.body)`**，否則無論內部 `z-index` 寫多大都會被鎖死在 `z-10` 底下！

| 層級分組 | `z-index` | 掛載方式 | 歸屬元件 | 規範說明 |
| :--- | :--- | :--- | :--- | :--- |
| **L0 背景氛圍** | `z-0` | `App` root | `AmbientDotWave.tsx` | 暖色光暈與點陣波浪 Canvas |
| **L1 主框架容器** | `z-10` | `App` root (**建立 Context**) | `App.tsx`（內含 `Sidebar z-30`、`FloatingCompanionStage z-20/z-[35]`、`PomodoroAvatarRing z-30`、`CompanionAvatarButton` 徽章 `z-40`、`AvatarFxOverlay z-20`、`WarmInteractiveCard z-10`、`BubbleActionChrome z-10`） | 所有頁面一般內容皆封裝於此層 |
| **L1.5 常駐小精靈** | `z-[32]` | `createPortal(body)` | `MascotOverlay.tsx`（非引導時） | 常駐不卸載；嚴格低於 Toast 與引導層 |
| **L2 輕提示浮動卡** | `z-[42]` | `App` root | `ProactiveToast.tsx`（含 `BreakCompanionToast.tsx`） | 不可蓋住聚光燈引導卡 |
| **L3 聚光燈暗幕** | `z-[44]` | `createPortal(body)` | `SpotlightTour.tsx`（SVG Mask 暗幕＋4 透明攔截板） | 壓過 L0–L2，低於所有彈窗 |
| **L3 高亮橘框** | `z-[45]` | `createPortal(body)` | `SpotlightTour.tsx`（`pointer-events-none`） | 與 SVG Mask 精準重合 |
| **L3 新手引導卡** | `z-[46]` | `createPortal(body)` | `SpotlightCard.tsx` | 磨砂導覽卡片／單行迷你條 |
| **L3 互動示範卡** | `z-[47]` | `createPortal(body)` | `DemoControlBar.tsx` | 貼近亮框中心之示範控制卡 |
| **L3 引導期小精靈** | `z-[48]` | `createPortal(body)` | `MascotOverlay.tsx`（`guideElevated === true`） | 站在引導／示範卡上方且低於所有彈窗 |
| **L4 抽屜與一級彈窗** | `z-50` | `createPortal(body)` | `NotificationDrawer.tsx`（內部卡片局部 `z-10`） | 通知中心抽屜 |
| **L4 一級業務彈窗** | `z-[60]` | `createPortal(body)` | `HabitFormModal.tsx`、`PersonaEditorModal.tsx`、`ProactiveRuleModal.tsx`、`TodoEditModal.tsx`、`TransactionEditModal.tsx`、`ScheduleEventModal.tsx` | 皆必走 Portal；自動觸發聚光燈暫隱 |
| **L4 次級互動彈窗** | `z-[65]` | `createPortal(body)` | `OpenLoopModal.tsx` | 待續話題詳情與新增 |
| **L5 巢狀彈窗** | `z-[75]` | `createPortal(body)` | `LorebookEditModal.tsx`、`ForgetMemoryModal.tsx`、`MemoryEditModal.tsx` | 可自一級彈窗內部開啟 |
| **L5 說明小書手冊** | `z-[78]` | `createPortal(body)` | `GuideDocModal.tsx` | **永遠高於引導層與業務彈窗**，點小書清晰可讀 |
| **L6 共用下拉選單** | `z-[82]` | `createPortal(body)` | `WarmSelect.tsx` | 高於 `z-[75]` 巢狀彈窗，避免選單掉到背後 |
| **L6 日期／月份選擇器** | `z-[84]` | `createPortal(body)` | `WarmDatePicker.tsx`、`WarmMonthPicker.tsx` | 高於 `WarmSelect` 與所有一般彈窗 |
| **L6 右鍵與懸停選單** | `z-[86]` | `createPortal(body)` | `BubbleContextMenu.tsx`、`ConversationItemMenu.tsx`、`HabitItemMenu.tsx`、`SidebarTooltip.tsx` | 全站最上層輕量選單與 Tooltip |
| **L7 危險確認窗** | `z-[90]` | `createPortal(body)` | `BackupRestoreConfirmModal.tsx` | 備份還原二次確認最高優先級 |

---

## 4. 本輪完整踩坑與 Bug 修復日誌（Pitfalls & Regressions Registry）

以下收錄本輪從健檢至最終精修所發現並解決的 **16 個真實問題**，作為日後維護與重構的防回歸清單：

### Pitfall 1：Tailwind v3 非 5 倍數透明度後綴失效與 `backdrop-blur-xs` 無效
- **症狀現象**：`SpotlightCard`、浮動選單與多個徽章背景完全變透明或無法套用指定模糊，淺色主題下幾乎沒有磨砂玻璃質感。
- **真正根因**：Tailwind CSS v3 僅內建 5 倍數透明度（`/5`, `/10`, ..., `/95`），如 `/96`、`/98`、`/12`、`/14`、`/16`、`/18`、`/22` 與 `backdrop-blur-xs` 皆為無效類別；且早期引導層沒有背景暗幕、暖白 `bg-[#FFFDF9]/[0.88]` 疊在同色系暖白卡片上幾乎看不出折射。
- **最終解法**：全面修正無效 `/NN` 為 `/[0.xx]` 或 `/95`、`backdrop-blur-xs` → `backdrop-blur-sm`（Commit `5ab1e92`）；搭配 SVG 圓角暗幕並將引導卡調為 `bg-[#FFFDF9]/[0.72] backdrop-blur-2xl backdrop-saturate-150` ＋ 內高光邊線。
- **防回歸紅線**：**Do** 在 Tailwind v3 使用 `/[0.xx]` 寫非 5 倍數透明度，並搭配暗幕提升毛玻璃對比。**Don't** 寫 `/12`、`/16`、`/98` 或 `backdrop-blur-xs`。

### Pitfall 2：某頁按「完成 ✓」後，切去其他未看分頁不再觸發引導
- **症狀現象**：新用戶設定完第 1 把 API Key 或從設定頁重播後按完成，重整或切到時間線／習慣追蹤頁就再也不顯示引導。
- **真正根因**：① `useOnboardingStore` 沒把 `active` 存入 `localStorage`，且啟動判斷硬綁 `providerCount === 0`；② 舊版 `220ms` 盲跳計時器在頁面載入中／子分頁／窄螢幕下連續呼叫 `nextStep`，半秒內把整頁靜默標記為已完成；③ 右上角 `✕` 直接綁定全域 `dismissAll`；④ 總覽「前往設定 →」呼叫 `skipCurrentPage` 作廢剩餘步驟。
- **最終解法**：持久化 `active`；「完成／略過／`✕`」全改為分頁獨立完成制（維持 `active = true`）；僅「不再顯示」才設 `dismissedAll = true`；重試等待目標上限 `1.92s`，找不到時暫停而非吃掉整頁；總覽跳設定加 `keepPageIncomplete: true`。
- **防回歸紅線**：**Do** 嚴格區分「本頁完成」與「全域不再顯示」。**Don't** 在 DOM 尚未掛載時自動標記該頁完成。

### Pitfall 3：聚光燈橘框與引導卡壓住小書教學彈窗與下拉選單
- **症狀現象**：設定頁開啟 `<BookOpen />` 教學視窗、`WarmSelect` 下拉選單或習慣表單時，橘框與引導卡浮在彈窗最上方擋字；且 `z-[75]` 巢狀彈窗內開 `WarmSelect`（原 `z-[70]`）會掉到背後。
- **真正根因**：舊版 `SpotlightTour` 層級過高（`z-[76]` / `z-[77]`），而 `GuideDocModal` 僅 `z-50`、`WarmSelect` 僅 `z-[70]`，且 `HabitFormModal` 未用 Portal 被鎖死在 `App.tsx` 的 `z-10` Stacking Context 內。
- **最終解法**：統一執行第 3 節全站 `z-index` 契約（聚光燈降至 `z-[44..48]`、`HabitFormModal` 補 Portal `z-[60]`、`GuideDocModal` 升至 `z-[78]`、`WarmSelect` 升至 `z-[82]`、日曆 `z-[84]`、選單 `z-[86]`），並加上 Modal 開啟自動暫隱偵測。
- **防回歸紅線**：**Do** 所有彈窗與覆蓋層一律走 `createPortal(..., document.body)` 並遵循第 3 節區間。**Don't** 把聚光燈層調到 `>= 50`。

### Pitfall 4：滾動時框體像橡皮筋飄移，滾出邊緣被壓扁成 24px 細條
- **症狀現象**：滑動頁面時高亮框落後真實卡片半拍，卡片部分離開視窗時框體被擠扁貼在螢幕上下緣。
- **真正根因**：高亮框套用了 `transition-all duration-300`，導致每幀 `rAF` 更新座標都在追趕舊動畫；且 `measureTarget` 使用 `Math.max(4, ...)` / `Math.min(vh - 4, ...)` 與 `Math.max(24, bottom - top)` 硬夾斷高度。
- **最終解法**：取消捲動期間的 CSS transition，純靠 `rAF` + `ResizeObserver` `0ms` 貼合真實 `getBoundingClientRect()`；移除夾斷邏輯。
- **防回歸紅線**：**Do** 滾動跟隨一律用 `rAF` 同步寫入真實座標。**Don't** 對隨捲動即時更新的元素掛 `transition-all duration-300`。

### Pitfall 5：手風琴展開晚一幀與超高設定大框擋住「儲存」按鈕
- **症狀現象**：設定頁步驟 1/4/6 透過 `autoExpandSection` 展開後，高亮框仍停在 `44px` 收合高度；且引導卡 fallback 固定停在右下角，正中蓋住所有面板的「儲存」按鈕。
- **真正根因**：`SettingsAccordionItem` 靠 `useEffect` 延遲一幀才把 `forceOpen` 轉為 `internalOpen`，且舊版 `SpotlightTour` 缺少 `ResizeObserver`；`computeCardPos` fallback 寫死右下角。
- **最終解法**：改為 `const isOpen = forceOpen || (open !== undefined ? open : internalOpen);` 首幀同步展開並綁定 `ResizeObserver`；滿寬超高大框改固定停靠左下角（側欄右緣 `+16px`），同時提供 `—` 摺疊成迷你條。
- **防回歸紅線**：**Do** 凡滿寬超高表單大框，引導卡一律避開右下角動作鈕區。**Don't** 依賴 `useEffect` 同步外部強制展開屬性。

### Pitfall 6：互動示範轉場過快、來不及看清每幕重點
- **症狀現象**：跨頁示範一閃而過，使用者還沒看清對話回執、熱力圖點亮與番茄鐘倒數就已經跳到下一頁。
- **真正根因**：早期幕次停留僅 `1–2s` 且缺乏過場緩衝倒數。
- **最終解法**：在 `useDemoDirector.ts` 新增 `waitWithBuffer()`，於第 `1→2`、`2→3`、`3→4` 幕之間各加入完整 **5 秒倒數緩衝**（`5s → 1s`），番茄鐘倒數影格放慢至 `850ms/格`，並保留隨時暫停與跳幕控制。
- **防回歸紅線**：**Do** 跨頁自動演出必保留足夠閱讀緩衝與暫停能力。

### Pitfall 7：示範期間 2.5D 頭像番茄鐘綠環沒秀出來、人物表情不明顯
- **症狀現象**：播放示範時看不到左下角（或對話側邊）頭像外圍的鼠尾草綠進度環，2.5D 夥伴也幾乎保持待機表情甚至冒出深夜 `zzz`。
- **真正根因**：① 聚光燈只框住右側輸入框或番茄鐘，把左側 `88px` 對話頭像（`-left-[44px]`）與左下角 `sidebar-avatar-dock` 壓在暗幕下；② 舊劇本只切 `Listening`/`Thinking` loop（對應 `expression: null`）且直接用 `castor.iki` 不存在的 `fang_happy`；③ 深夜時段 `resolveEffectivePerformance` 會在 Cue 過期後立即落回 `zzz` 睡覺表情。
- **最終解法**：對話頁聯集 `[data-avatar-anchor="chat-stage"]` 進亮框；第 2、3 幕透過 `secondaryHighlightTarget: "sidebar-avatar-dock"` 同步正圓挖空點亮頭像；新增 `pickDemoExpression()` 自動對應角色包支援表情；將各幕 `holdMs` 拉長至 `6500`–`10000ms` 蓋過深夜預設待機。
- **防回歸紅線**：**Do** 派發角色表情前一律經過角色包支援度檢查（fallback 到 `laugh` / `smile`）。**Don't** 在示範 `holdMs` 過短的情況下期望表情能持續跨越整個幕次。

### Pitfall 8：互動示範說明條遠掛螢幕正上方，上下兩處字分散視線
- **症狀現象**：示範進行時，控制膠囊固定在視窗頂端，而亮框與打字畫面在畫面底部，眼睛得上下來回找重點。
- **真正根因**：舊版 `DemoControlBar` 寫死 `fixed top-3 left-1/2 -translate-x-1/2`，完全未參考亮框幾何座標。
- **最終解法**：將 `DemoControlBar` 收進 `SpotlightTour` 並改用 `computeDemoCardStyle(demoAnchorBox, ...)`，智慧貼在亮框中心正旁邊，統一採用磨砂卡片樣式，並將膠囊文字精簡為 `互動示範`。
- **防回歸紅線**：**Do** 狀態解說卡一律貼近當前視覺焦點，維持單一視線中心。

### Pitfall 9：四片矩形拼合暗幕造成圓角外框與亮框直角不重合
- **症狀現象**：放大檢視亮框四個角落時，橘色圓角框外面露出一小塊直角的透明白底／灰影，感覺框體沒貼合。
- **真正根因**：`Top/Bottom/Left/Right` 四塊直角 `<div>` 只能挖出 **90° 矩形洞**，無法裁出 `border-radius: 16px` 或正圓頭像視窗。
- **最終解法**：視覺暗幕改用單一全螢幕 `<div>` 搭配 `buildSpotlightMaskUrl()` 產生的 SVG `<mask>`（`rx = 16px` 或正圓），橘框改為 `box-border border-2` 共用完全相同的 `(top, left, width, height, radius)`；原本四塊無色透明 `<div>` 僅保留作為框外點擊攔截板。
- **防回歸紅線**：**Do** 視覺挖空一律用 SVG Mask；互動阻斷用透明板。**Don't** 用四塊帶背景色的直角遮罩去包圓角邊框。

### Pitfall 10：像素小精靈在示範與引導時被壓暗在暗幕後面，或未站上對話卡
- **症狀現象**：暗幕開啟後，可愛的像素小精靈被壓在 `z-[44]` 後方變模糊，且不會站到當前正在解說的卡片上。
- **真正根因**：`MascotOverlay` 原本被鎖在 `App.tsx` 的 `z-10` Context 內（`z-[32]`），且 `mascotRails.ts` 未認識引導／示範卡片軌道。
- **最終解法**：`DemoControlBar` 與 `SpotlightCard` 分別掛上 `data-mascot-rail="demo-card"` / `"tour-card"`；`mascotRails.ts` 優先鎖定該軌道；`MascotOverlay` 於引導／示範期間將 `z-index` 提至 `z-[48]`（高於暗幕與卡片、低於所有彈窗）。
- **防回歸紅線**：**Do** 讓小精靈最高停在 `z-[48]`，確保永遠不會蓋住小書與彈窗。

### Pitfall 11：對話框瞬跳且小精靈缺乏跳躍過場（互動示範 & 一般引導皆同）
- **症狀現象**：切換步驟或幕次時，對話卡瞬間閃現到新座標（或混用 `top`/`bottom` 導致瀏覽器無法補間），小精靈也像瞬移一樣跳格。
- **真正根因**：① `computeCardStyle` 與 `computeDemoCardStyle` 在某些分支回傳 `bottom`、某些分支回傳 `top`，CSS 無法跨屬性補間；② `mascotRails` 讀到滑行中的即時 `getBoundingClientRect()`，導致小精靈目標不斷移動；③ `hop` 缺乏獨立可調時長與 ease-in-out 弧線。
- **最終解法**：兩套定位函式統一輸出 `{ top, left }` 並套用 `duration-500 ease-[cubic-bezier(0.22,1,0.36,1)]`；卡片輸出落點屬性 `data-demo-target-x/y` 供 `mascotRails` 直接瞄準終點；`mascotTick` 新增 `hopDuration` 與 ease-in-out 拋物線，切步時觸發 `0.78s` 滑順弧線跳躍。
- **防回歸紅線**：**Do** 任何會動態轉場定位的浮動卡，座標屬性集合（`top` + `left`）必須全程固定一致。

### Pitfall 12：「長期畫像、做夢整理與多人格」右側高欄引導卡位置跑去左下角
- **症狀現象**：在對話頁最後一步聚焦右側 `agent-right-panel` 時，引導卡沒有貼在面板旁邊，反而遠飛到螢幕最左下角。
- **真正根因**：`computeCardStyle` 在 `isTall` 分支直接寫死 `return { top: bottomDockedY, left: sidebarRight + 16 }`，沒區分「右側窄高欄」與「滿寬超高大框」。
- **最終解法**：`isTall` 改為先判斷水平空間——右側高欄貼左緣垂直置中，左側高欄貼右緣垂直置中，僅滿寬超高大框才停靠左下角避讓儲存鈕。
- **防回歸紅線**：**Do** 新增任何窄高欄錨點時，優先讓卡片垂直置中貼在內側空白處。

### Pitfall 13：設定頁遇到超出視窗的折疊區時，滾輪滑動與跳躍動畫卡頓
- **症狀現象**：在設定頁從步驟 1 切往畫面外的步驟 4/6 時，引導卡邊滑邊抖，小精靈在半空被來回拉扯。
- **真正根因**：`window.scrollTo({ behavior: "smooth" })` 在 `450ms` 內連發數十次 `scroll` 事件，每次都改寫卡片 `top` 並覆寫小精靈飛行中的 `hopToX` / `hopToY`。
- **最終解法**：`useSpotlightGeometry` 新增 `cardBox` 落點預判——啟動平滑捲動當下即依 `desiredScrollY` 算出最終視窗座標先交給卡片一次到位；`useMascotController` 在 `hop` 期間過濾 `<= 18px` 的微小落點抖動。
- **防回歸紅線**：**Do** 同時驅動平滑捲動與跳躍動畫時，先預判捲動終點座標，不要讓兩套動畫互相追逐。

### Pitfall 14：設定頁「個人與夥伴設定」展開瞬間因載入 2.5D 模型卡頓
- **症狀現象**：進到步驟 4 或手動展開「個人與夥伴設定」瞬間，畫面明顯頓一下才冒出角色。
- **真正根因**：`SettingsAccordionItem` 收合時預設會卸載 `<AvatarPreviewPanel />`，展開當下才同步建立第二個 WebGL2 Context 並解析 `.iki` 模型與貼圖，阻塞主執行緒；而若直接改為掛載即預載，則會反過來拖慢**剛切進設定頁**時的轉場與小精靈跳躍。
- **最終解法**：在 `SettingsAccordionItem` 新增 `keepMounted`（收合時 `h-0 overflow-hidden invisible pointer-events-none`），並搭配 **`950ms` 延後掛載計時器**——剛進設定頁時 `0` 阻塞，等 `0.78s` 小精靈跳完落地後在背景靜默預載，使用者滑到步驟 4 展開時即 `0ms` 絲滑呈現（若使用者提前點開則立即掛載）。
- **防回歸紅線**：**Do** 重資源預載（如 WebGL2 / 大型 Canvas）一律避開頁面轉場動畫首秒。

### Pitfall 15：從互動示範直接按「結束並設定」或 `✕` 時小精靈跳躍卡頓
- **症狀現象**：示範中途直接點擊「結束並設定」或右上角 `✕` 時，小精靈會突然消失閃一下、或先往螢幕底部亂衝再急轉彎卡住。
- **真正根因**：① `MascotOverlay` 原本用 `if (guideElevated) return createPortal(...)` 條件切換掛載位置，當 `guideElevated` 變回 `false` 時整個 `MascotOverlayInner` 被卸載重建、`simRef` 歸零；② 點「結束並設定」同一幀同步清空示範卡與切去 `/settings`，在設定頁還在 `loading`（尚未出現 `tour-card`）的短暫空窗期，`useMascotController` 誤判軌道消失而把小精靈射向 `window-bottom`，`140ms` 後又拉回 `tour-card`。
- **最終解法**：① `MascotOverlay` 改為**全程常駐 `createPortal(..., document.body)`**，只切換 `z-[48]` ↔ `z-[32]`；② `useMascotController` 新增 `guideMode`：在引導交棒空窗期原地穩住不亂跳；③ 抽離 `demoHandoff.ts` 等待 `[data-tour-id="settings-llm-provider"]` 掛載＋雙 `rAF` 穩定後才同一幀切換卡片。
- **防回歸紅線**：**Don't** 依據狀態動態決定要不要包 `createPortal`（會強制 React 銷毀重建 DOM 與 Ref）。

### Pitfall 16：第 4 幕「無痕清空」太立即、卡片瞬飛頂端並卡幀
- **症狀現象**：第 4/4 幕顯示「無痕清空全部示範資料，立即交棒至設定頁！」不到一秒，卡片先瞬間飛往畫面正上方，緊接著清空大量狀態＋切頁＋建立 WebGL2 全擠在同一幀造成明顯卡頓。
- **真正根因**：① `useDemoDirector` 直接把 `highlightTarget` 設為 `null`（`computeDemoCardStyle(null)` 跳往 `top: 24px` 置中）；② 僅 `sleep(900)` 就把全部清理、路由切換、API 請求與重型掛載塞進同一個 tick。
- **最終解法**：① `SpotlightTour` 維護 `lastDemoBoxRef`，第 4 幕清空期間示範卡穩停原地不瞬飛；② 改寫為**三拍漸進清空**（番茄鐘與時間軸 `850ms` → 習慣與訊息 `950ms` → 提示前往設定 `850ms`）再交給 `runDemoSettingsHandoff()` 分幀切換；③ 交棒前先強制 `paused: false`，避免使用者暫停中點結束導致協程永遠卡住。
- **防回歸紅線**：**Do** 跨頁收尾時將狀態清空、路由切換與卡片替換拆開跨幀執行，並保留 `lastAnchorBox` 避免最後一拍瞬飛。

---

## 5. 未來擴充新流程標準作業指南（Extension Playbook）

### 5.1 如何幫既有頁面或全新頁面新增引導步驟（Checklist）

- [ ] **Step 1 掛載錨點**：在目標卡片或元素加上唯一 `data-tour-id="<page>-<section>"`；若外層是 `<WarmInteractiveCard>` 或 `<SettingsAccordionItem>`，直接傳入 `dataTourId` prop。
- [ ] **Step 2 檢查是否屬於折疊區**：若目標預設收合，參考 `SettingsExpandSection` 模式在 `tourSteps.ts` 補上 `autoExpandSection`，並確認該折疊區以 `forceOpen || internalOpen` **首幀同步展開**。
- [ ] **Step 3 評估是否為重資源區塊**：若折疊區內含 WebGL2 / 大型圖表，加上 `keepMounted`（利用內建 `950ms` 延後預載），避免展開瞬間與轉場動畫搶主執行緒。
- [ ] **Step 4 補寫步驟文案**：於 `frontend/src/components/onboarding/tourSteps.ts` 的 `TOUR_STEPS_BY_PAGE` 新增 `target`、`title`、`description`（建議 1–2 句白話說明）；若為跨頁捷徑且不想作廢本頁剩餘步驟，設定 `keepPageIncomplete: true`。
- [ ] **Step 5 若為全新頂層分頁**：同步將新 `NavTab` 加入 `useOnboardingStore.ts` 的 `ALL_TOUR_PAGES` 與 `TOUR_PAGE_LABELS`。
- [ ] **Step 6 檢查超高框與窄欄停靠**：在 `1280×720` 與 `1440×900` 視窗實測該目標，確認若 `height > vh - 180px` 時，引導卡不會蓋住右下角主要儲存按鈕。

### 5.2 如何新增一段新的互動沙盒示範流程／新幕次（Checklist）

- [ ] **Step 1 配置負數 ID 區段**：於 `stores/onboardingDemoHelpers.ts` 規劃不衝突的負數 ID（例：財務示範可使用 `-9301`～`-9399`），確保絕不會與真實 SQLite 自增主鍵相撞。
- [ ] **Step 2 新增純合併 Helper**：在 `onboardingDemoHelpers.ts` 寫純函式 `mergeDemo<Domain>(realData, demoData)`，並在 `useOnboardingDemoStore.ts` 補對應欄位與 `INITIAL_DEMO_DATA` 初始值（`resetDemoState` 會自動一併歸零）。
- [ ] **Step 3 頁面層採 `useMemo` 投影**：頁面元件保留原始後端 `useState` 不動，只以 `useMemo` 計算 `effective*` 給渲染層使用。
- [ ] **Step 4 補齊防輪詢與防誤寫 Guards**：
  - 所有背景輪詢 Hook 在 `demoActive` 時必須跳過或傳入 `disabled`。
  - 所有點擊／提交／編輯／刪除 handler 開頭攔截 `if (id < 0) return;` 或 `if (demoActive) return;`。
  - 若目標頁面可能被 feature flag 隱藏，參考 `App.tsx` 的 `habits` 條件在 `demoActive` 期間暫時放行。
- [ ] **Step 5 編排劇本與表情**：將靜態假資料與影格定義放進 `demoScriptPayloads.ts`（角色表情一律經過 `pickDemoExpression`），在 `useDemoDirector.ts` 使用 `sleep(ms, token)` 與 `waitWithBuffer()` 串接，確保隨時可暫停、跳幕與取消。
- [ ] **Step 6 接上收尾清空**：在 `useDemoDirector.ts` 第 4 幕與 `demoHandoff.ts` 補上新欄位的分拍清空，並在 `demoActive` 退出時恢復任何暫時變更的 UI 偏好（如 `chatStageExpanded`）。

### 5.3 擴充時的必守效能與紅線檢查清單

- [ ] **單檔行數紅線**：所有新增／修改的 `.ts`、`.tsx`、`.css` 檔案必須 **`<= 300` 行**（新檔目標 `<= 200` 行）；本文件 `.md` 與其他手冊不受此限。
- [ ] **保護檔零變動**：除非任務明確要求，維持 `frontend/src/components/common/IkiAvatarCanvas.tsx`、`frontend/src/index.css` 與 `backend/` 為 `0` 行變動。
- [ ] **TypeScript 與前端紅線**：`strict: true`、零 `any`、零 UI 元件裸 `fetch`、零原生 `<select>`、零原生 `<input type="date|month">`。
- [ ] **DOM 監聽紅線**：`MutationObserver` 監聽 `document.body` 時**嚴禁 `subtree: true`**，一律使用 `{ childList: true, subtree: false }`。
- [ ] **常駐 Portal 紅線**：跨層級動態浮動元件（如小精靈）一律常駐 `createPortal(..., document.body)` 並只切換 `z-index` class，不可依狀態切換是否使用 Portal。
- [ ] **動畫順滑紅線**：隨捲動即時貼合的框體不可掛 `transition-all duration-300`；動態滑移的對話卡必須固定使用 `{ top, left }`；平滑捲動與跳躍動畫並存時必須先預判捲動落點。
- [ ] **Tailwind v3 透明度紅線**：非 5 倍數 hex 透明度一律寫成 `/[0.xx]`（禁止 `/12`、`/16`、`/98`、`/96`、`backdrop-blur-xs`）。
- [ ] **建置驗證**：任何程式碼改動後，必須在 `frontend/` 下通過 `tsc --noEmit`、`tsc -b` 與 `vite build`（Exit Code `0`）。

---

## 6. 維護與驗證指令參考

在 `projects/WASAT/frontend/` 執行以下指令驗證（Windows 若環境未將 `pnpm` 加入 PATH，可直接透過 `node` 呼叫本地套件）：

```bash
# TypeScript 嚴格型別檢查與專案引用檢查
node ./node_modules/typescript/bin/tsc --noEmit
node ./node_modules/typescript/bin/tsc -b

# 正式生產建置
node ./node_modules/vite/bin/vite.js build
```

確認所有程式碼改動未違反紅線：

1. `backend/`、`frontend/src/components/common/IkiAvatarCanvas.tsx` 與 `frontend/src/index.css` 維持無未授權變動。
2. `frontend/src/` 內無超過 `300` 行的 `.ts` / `.tsx` / `.css` 檔案。
3. 所有新增的彈窗、抽屜、下拉選單與 Tooltip 皆已正確對應第 3 節 `z-index` 層級契約並走 `createPortal(..., document.body)`。
4. `docs/PROGRESS.md` 維持簡潔且 `<= 60` 行。
