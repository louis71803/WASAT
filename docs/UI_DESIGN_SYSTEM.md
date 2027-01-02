# W.A.S.A.T. UI 設計規範（Warm Sunlit Study Design System）

> **單一視覺真相來源（Single Source of Truth）**：本規範提煉自使用者細修定版的 4 個黃金標竿頁——**總覽（`DashboardPage`）**、**設定（`SettingsPage`）**、**時間線與番茄鐘（`TimelinePage` / `TimelineEventList`）** 與 **習慣（`HabitsPage` / `HabitCard` / `HabitItemMenu`）**。
> 凡新增或修改 `frontend/src/` 任何頁面與元件，**必須嚴格遵循本文件**，禁止自行發明新框線系統、冷藍／紫羅蘭 `slate-*`/`indigo-*` 色票或破壞兩層卡片階層。

---

## 1. 暖陽書房核心色票（CSS Variables）

定義於 `frontend/src/index.css`：

| 用途 | Light（暖陽紙本） | Dark（暖炭書房） | CSS 變數 / Hex |
| :--- | :--- | :--- | :--- |
| 頁面畫布 | `#EFEAE0` | `#151311` | `var(--wasat-canvas)` |
| 卡片表層 | `#FFFDF9` | `#211E1B` | `var(--wasat-surface)` |
| 內層項目底色 | `#F7F3EB` | `#2A2622` | `var(--wasat-surface-muted)` |
| 實線細框 | `#E5DDD0` | `#342F2A` | `var(--wasat-border)` |
| 強化框線 | `#D6CBB8` | `#453E37` | `var(--wasat-border-strong)` |
| 主文字 / 次文字 | `#2C2621` / `#756B61` | `#F2ECE4` / `#A3988C` | `var(--wasat-text)` / `var(--wasat-text-muted)` |
| 主強調（赤陶暖橘） | `#D97757`（hover `#C46344`） | `#E88D6D`（hover `#F09D80`） | `var(--wasat-accent)` / `var(--wasat-accent-soft)` |
| 達成／健康（鼠尾草綠） | `#4F8A6E` | `#6EB08F` | `var(--wasat-sage)` |
| 提醒／探索（琥珀暖金） | `#D4954A` | `#E5AD61` | 卡片 `glowTone="amber"` |
| 警示／刪除（暖磚紅） | `#C4554D` | `#E07A73` | 僅用於不可逆刪除動作 |

---

## 2. 兩層卡片系統與滑鼠追隨光暈規範（最高優先）

### 2.1 第一層：外層主卡片（`<WarmInteractiveCard>`）

直接座落於頁面畫布上的獨立大卡片（如總覽 Bento 卡、設定兩大分類卡、日程事件時間軸卡、習慣卡、目標追蹤頁母目標卡），**一律使用 `frontend/src/components/common/WarmInteractiveCard.tsx`**，嚴禁手寫複製品：

- **確切外殼 class**：
  ```tsx
  wasat-interactive-card relative overflow-hidden rounded-2xl
  bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md
  border border-dashed border-[#DFD4C4]/90 dark:border-[#3A342E]/90
  text-[var(--wasat-text)]
  ```
- **`glowTone` 色調分工**：`terracotta`（主互動／進行中）、`sage`（習慣／待辦／達成）、`amber`（時間軸／探索／提醒）、`neutral`（中立資訊／裝置）。
- **`padding` 規格**：標準區塊用 `padding="md"`（`p-4`），緊湊 KPI 卡用 `padding="sm"`（`p-3.5`）。
- **滑鼠追隨暖光機制（Mouse-Follow Spotlight）**：
  - `WarmInteractiveCard` 透過 `onPointerMove` 在卡片自身掛載 `--mx` / `--my` / `--sx` / `--sy` / `--edge` / `--card-glow`。
  - `index.css` 內光暈層以 `radial-gradient(240px circle at var(--mx) var(--my), var(--card-glow), transparent 68%)` 渲染，並於 `:hover` 附帶柔和 `translateY(-2px)` 微浮與方向暖影。
- **防跨卡滲亮鐵律（必守！）**：
  1. `index.css` 必須使用**直接子代選擇器** `.wasat-interactive-card:hover > .wasat-interactive-card-glow { opacity: 1; }`，嚴禁退回後代空格選擇器。
  2. **嚴禁在 `<WarmInteractiveCard>` 內部再巢狀包裹另一個 `<WarmInteractiveCard>`**！若某元件需同時獨立出現於畫布與嵌入大卡內部（如 `SettingsAccordionItem`、`LlmProviderPanel`、`GoalTreeCard`），必須提供 `embedded?: boolean` 屬性：獨立顯示時用 `<WarmInteractiveCard>`，嵌入時改用下方第二層實線暖框。

### 2.2 第二層：內層清單項目卡（對齊「日程事件時間軸」標竿）

凡位於 `<WarmInteractiveCard>` 內部的清單列（行程、待辦、目標子行動、大掃除提案、學習筆記列），**一律使用獨立圓角實線暖框 ＋ 項目間距**，嚴禁使用滿寬水平分隔線（`border-t` / `divide-y`）生硬切塊：

- **確切標竿 class**（取自 `TimelineEventList.tsx` / `DashboardTodoCard.tsx`）：
  ```tsx
  p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)]
  text-xs transition-colors cursor-pointer
  hover:border-[#D97757]/50 hover:bg-[#D97757]/[0.04]
  focus:outline-none focus:ring-2 focus:ring-[#D97757]/30
  ```
  （待辦／習慣類可改用鼠尾草綠 hover：`hover:border-[#4F8A6E]/45 hover:bg-[#4F8A6E]/[0.04]`。）
- **清單間距**：兄弟列容器一律使用 `space-y-2` 或 `space-y-2.5`，確保每筆項目四邊圓角與獨立留白清楚呼吸。
- **群組命名隔離**：若卡片或單列需使用 Tailwind `group`，一律使用命名群組（如 `group/goal-card`、`group/child-row`），禁止未命名 `group` 污染兄弟或子元件。

---

## 3. 按鈕、篩選膠囊與 `⋮` 三點選單規範

1. **頁面頂部分頁膠囊**（對齊 `TimelineSubTabBar.tsx`、`HabitsPage.tsx`）：
   - 外殼：`flex flex-wrap items-center gap-1 p-1 bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md border border-dashed border-[#DFD4C4] dark:border-[#3A342E] shadow-sm rounded-2xl text-xs font-bold`
   - 按鈕：`px-2.5 xl:px-3.5 py-1.5 rounded-xl whitespace-nowrap transition`（1024px–1280px 窄屏不折行）。
2. **主行動按鈕**：
   - 暖橘主鈕：`bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold rounded-full`（或卡內 `rounded-xl`）。
   - 鼠尾草次主鈕：`bg-[#4F8A6E] hover:bg-[#3F745B] text-white font-bold rounded-xl`。
   - 習慣卡底部一律呈現俐落滿寬主按鈕，**禁止在主按鈕旁塞重複功能小圖示**。
3. **`⋮` 三點選單規範**（對齊 `HabitItemMenu.tsx`、`GoalItemMenu.tsx`）：
   - 透過 `createPortal(..., document.body)` 渲染於 `fixed z-[86]`，自動依視口寬高夾限位置（絕不被 `overflow-hidden` 裁切），監聽外部點擊、Esc、捲動與 resize 自動關閉，全程 `e.stopPropagation()`。
   - **內容極簡鐵律**：`⋮` 選單**僅承載物件管理動作**（編輯、歸屬／移出、封存、連結管理、分隔線 ＋ 暖磚紅刪除），**禁止塞入與點擊整卡重複的高頻日常操作**（例如習慣選單固定維持「編輯習慣／封存習慣／刪除習慣」3 項，不放「寫筆記」）。
   - 目標母卡與子行動列右側最多僅顯示「（選配）1 顆輕量 `+1` 探索鈕 ＋ 1 顆 `⋮`」。

---

## 4. 表單輸入、彈窗（Modal）與圖表規範

1. **表單控件**：
   - 下拉選單一律用 `<WarmSelect />`，日期用 `<WarmDatePicker />`，月份用 `<WarmMonthPicker />`，禁止原生醜陋 `<select>` 或 `slate-*/indigo-*`。
   - 文字輸入框：`px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]`。
2. **Modal 彈窗與 Z-Index 階層**：
   - 一律 `createPortal(..., document.body)` 掛載，遮罩 `fixed inset-0 z-[60] bg-black/45 backdrop-blur-sm p-4`（二級彈窗 `z-[70]`、文件彈窗 `z-[78]`、`WarmSelect` `z-[82]`、日期選單 `z-[84]`、`⋮` 選單 `z-[86]`）。
   - 外殼：`rounded-3xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] shadow-2xl overflow-hidden`。
3. **Recharts 圖表與 Markdown**：
   - 所有 Recharts 圖表必透過 `frontend/src/components/common/warmChartTheme.ts` 的 `getWarmChartTheme(darkMode)` 與 `WARM_CHART_PALETTE` 統一配色，嚴禁手寫冷藍／紫色。
   - 夥伴長信、週／月回顧短評與日記內容一律使用 `<SimpleMarkdown />` 渲染。
