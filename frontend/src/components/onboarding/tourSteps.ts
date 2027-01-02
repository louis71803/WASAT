import type { NavTab } from "@/components/layout/Sidebar";

export type SettingsExpandSection = "providers" | "companion" | "backup";

export interface TourStep {
  target: string;
  title: string;
  description: string;
  autoExpandSection?: SettingsExpandSection;
  showDemoButton?: boolean;
  actionButton?: {
    label: string;
    targetTab: NavTab;
    keepPageIncomplete?: boolean;
  };
}

export const TOUR_STEPS_BY_PAGE: Record<NavTab, TourStep[]> = {
  dashboard: [
    {
      target: "sidebar-settings",
      title: "先連上 AI 大腦，或先看 30 秒互動示範",
      description:
        "點擊左下角「設定」貼入任一 AI 供應商金鑰即可開聊；還沒準備金鑰也沒關係，可先點下方體驗免 Key 互動示範或繼續逛總覽。",
      showDemoButton: true,
      actionButton: {
        label: "前往設定 →",
        targetTab: "settings",
        keepPageIncomplete: true,
      },
    },
    {
      target: "dashboard-finance",
      title: "本月財務總覽與三視圖",
      description:
        "一鍵切換每日、累計與分類花費圖表，搭配多幣別切換與底部預算剩餘額度，即時掌握本月開銷節奏。",
    },
    {
      target: "dashboard-quick-expense",
      title: "快速手動記帳",
      description:
        "支援支出、收入與跨帳戶轉帳，選好幣別、分類與標籤送出即可寫入 Firefly III，同時觸發夥伴開心慶祝。",
    },
    {
      target: "dashboard-recent-tx",
      title: "近期交易與錯帳刪除",
      description:
        "顯示最新入帳明細；點擊任一筆交易即可直接修改金額、分類、標籤，或一鍵刪除錯帳。",
    },
    {
      target: "dashboard-cubic",
      title: "HoloCubic 桌面終端模擬器",
      description:
        "與實體硬體共用 /ws/cubic 協議，即時同步待機時鐘、記帳彈窗、番茄鐘與 20-20-20 護眼提醒。",
    },
    {
      target: "dashboard-todos",
      title: "待辦日程清單",
      description:
        "集中列出待處理任務與提醒；按左側圓圈直接勾選完成，或點擊卡片修改日期、分類與備註。",
    },
  ],
  settings: [
    {
      target: "settings-llm-provider",
      title: "步驟 1：設定 AI 供應商（可現在填寫或先略過）",
      description:
        "貼入 OpenAI / Gemini / Ollama / LiteLLM 連線資訊並儲存即可解鎖對話；想先體驗流程也可點下方看 30 秒互動示範。",
      autoExpandSection: "providers",
      showDemoButton: true,
    },
    {
      target: "settings-model-roles",
      title: "步驟 2：分配五角色模型與白話指南",
      description:
        "替主對話、背景任務、語意記憶、視覺閱讀與智慧分流挑選合適模型；點右側小書圖示可看白話手冊，按「測試」立即驗證。",
    },
    {
      target: "settings-appearance-bar",
      title: "步驟 3：外觀主題、邊框小精靈與引導重播",
      description:
        "隨時切換暖陽淺色／暖炭深色、開啟邊框小精靈配色，或從這裡再次重播新手引導與 30 秒互動示範。",
    },
    {
      target: "settings-companion",
      title: "步驟 4：個人稱呼與 2.5D 夥伴舞台",
      description:
        "設定你的稱呼、時區與助理名稱，並預覽切換官方雙胞胎（Castor / Pollux）表情、動作與跟隨眼神。",
      autoExpandSection: "companion",
    },
    {
      target: "settings-external-integrations",
      title: "步驟 5：選配外部整合服務",
      description:
        "Firefly III 記帳、Discord 機器人、Google 日曆與待辦、連網搜尋與梗圖互動全收於此，全部可先略過、需要再展開。",
    },
    {
      target: "settings-backup",
      title: "步驟 6：一鍵本機熱備份與快照還原",
      description:
        "所有對話、日記、習慣與記憶皆存放於本機 SQLite，隨時可下載 .zip 完整備份，或由每日 04:15 自動快照安全還原。",
      autoExpandSection: "backup",
    },
  ],
  agent: [
    {
      target: "agent-left-sidebar",
      title: "對話、日記切換與統一記憶搜尋",
      description:
        "上方切換「💬 對話」與「📓 日記」，下方搜尋框一次檢索歷史對話、手寫日記與夥伴記憶並點擊跳轉定位。",
    },
    {
      target: "agent-main-stage",
      title: "對話工作區與手寫日記舞台",
      description:
        "對話模式下夥伴會以分段氣泡回覆並附上工具回執與記帳確認卡；切至日記模式則支援 Markdown 撰寫與夥伴頁邊批註。",
    },
    {
      target: "agent-chat-input",
      title: "自然開聊、貼圖與拖曳 PDF",
      description:
        "一句話同時指示記帳、建習慣、排程或啟動番茄鐘，也能直接 Ctrl+V 貼上發票截圖或拖曳 PDF 讓夥伴幫你讀。",
    },
    {
      target: "agent-right-panel",
      title: "長期畫像、做夢整理與多人格",
      description:
        "檢視並編輯夥伴記住的生活畫像（L1）、檢視每日／每週做夢整理，或一鍵切換 Castor / Pollux 與編輯世界觀彩蛋。",
    },
  ],
  timeline: [
    {
      target: "timeline-toolbar",
      title: "模式切換與日／週／月時間範圍",
      description:
        "上方可在「時間線與番茄鐘」、「週回顧」、「月度回顧」和「年度回顧」間切換，下方日曆與 DAY / WEEK / MONTH 鈕可快速瀏覽不同區間。",
    },
    {
      target: "timeline-kpis",
      title: "行程與專注 KPI 總覽",
      description:
        "即時彙總該時段的總事件數、完成件數與累計專注時數，每完成一顆番茄鐘便會自動計入統計。",
    },
    {
      target: "timeline-charts",
      title: "分類耗時圓餅圖與柱狀圖",
      description:
        "依智慧分類視覺化你的時間分配，滑鼠移上色塊即可查看該分類佔比與前三大行程明細。",
    },
    {
      target: "timeline-pomodoro",
      title: "專注番茄鐘控制器",
      description:
        "輸入專注任務並啟動 25 分鐘倒數，左下角夥伴頭像外緣會同步浮現極細綠色進度環，完成後自動寫入時間軸。",
    },
    {
      target: "timeline-events",
      title: "日程事件時間軸",
      description:
        "整合排程、提醒與已完成的番茄鐘紀錄；點擊任一行程或提醒即可直接編輯時間、狀態與分類。",
    },
    {
      target: "timeline-todos",
      title: "待辦清單 (Todos)",
      description:
        "隨時在右側快速新增待辦或勾選完成，已連結 Google Tasks 的項目會自動顯示同步徽章並雙向更新。",
    },
  ],
  habits: [
    {
      target: "habits-create-btn",
      title: "建立每日或每週彈性習慣",
      description:
        "點此新增自訂圖示、熱力圖色系與每日次數或每週目標天數，也能直接用語音／對話請夥伴幫你建立。",
    },
    {
      target: "habits-stats",
      title: "四維習慣統計 KPI",
      description:
        "一眼掌握今日每日習慣完成率、本週彈性習慣達標數、年度活躍天數與最長連續紀錄（Streak）。",
    },
    {
      target: "habits-heatmap",
      title: "年度 365 天習慣熱力圖",
      description:
        "上方膠囊可篩選單一或全部習慣，滑鼠移上任一方格即可查看當日打卡明細，累積一整年的可視化軌跡。",
    },
    {
      target: "habits-list",
      title: "追蹤中習慣與一鍵打卡",
      description:
        "按「+1 打卡」立即推進進度條並觸發夥伴與小精靈同步慶祝，也可撤銷當日誤點或從右側 ⋮ 選單編輯與封存。",
    },
  ],
};

export function getActiveAutoExpandSection(
  page: NavTab,
  active: boolean,
  dismissedAll: boolean,
  completedPages: Record<string, boolean>,
  currentStepIndex: number
): SettingsExpandSection | null {
  if (!active || dismissedAll || completedPages[page]) return null;
  const steps = TOUR_STEPS_BY_PAGE[page];
  return steps[currentStepIndex]?.autoExpandSection ?? null;
}
