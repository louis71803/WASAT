import type { NavTab } from "@/components/layout/Sidebar";

export type SettingsExpandSection = "providers" | "companion" | "backup";

export interface TourStep {
  target: string;
  title: string;
  description: string;
  autoExpandSection?: SettingsExpandSection;
  actionButton?: {
    label: string;
    targetTab: NavTab;
  };
}

export const TOUR_STEPS_BY_PAGE: Record<NavTab, TourStep[]> = {
  dashboard: [
    {
      target: "sidebar-settings",
      title: "先連上 AI 大腦",
      description: "點這裡前往「系統設定」貼入任一 AI 供應商金鑰即可開始使用，也可先略過逛逛總覽。",
      actionButton: { label: "前往設定 →", targetTab: "settings" },
    },
    {
      target: "dashboard-finance",
      title: "財務總覽與三視圖",
      description: "支援每日、累計與分類切換，下方點擊任一交易或待辦即可直接修改。",
    },
    {
      target: "dashboard-cubic",
      title: "桌面終端模擬器",
      description: "即時顯示時間、番茄鐘與護眼提醒，不買硬體也能先體驗。",
    },
  ],
  settings: [
    {
      target: "settings-llm-provider",
      title: "步驟 1：設定 AI 供應商（可現在填寫或略過）",
      description: "貼入任一 OpenAI / Gemini / Ollama / LiteLLM 連線資訊並儲存即可解鎖對話；想先逛逛也可直接按右方箭頭略過。",
      autoExpandSection: "providers",
    },
    {
      target: "settings-model-roles",
      title: "步驟 2：分配五角色模型",
      description: "替主對話、背景任務、記憶與視覺挑選模型；點右側小書圖示可看白話說明。",
    },
    {
      target: "settings-companion",
      title: "步驟 3：稱呼與 2.5D 夥伴",
      description: "設定你的稱呼、時區，並挑選或預覽雙胞胎夥伴（Castor / Pollux）。",
      autoExpandSection: "companion",
    },
    {
      target: "settings-external-integrations",
      title: "步驟 4：選配外部服務",
      description: "Firefly III 記帳、Discord、Google 日曆、連網搜尋與梗圖互動都在這裡，全部可先略過、有需要再展開。",
    },
    {
      target: "settings-backup",
      title: "步驟 5：一鍵本機備份",
      description: "所有日記、習慣與記憶都在本機，隨時可下載 .zip 完整備份或由每日快照還原。",
      autoExpandSection: "backup",
    },
  ],
  agent: [
    {
      target: "agent-chat-input",
      title: "自然開聊或傳圖／PDF",
      description: "直接說話記帳、排程、打卡，或貼上發票與文件交給夥伴讀。",
    },
    {
      target: "agent-left-sidebar",
      title: "對話、日記與統一搜尋",
      description: "左上切換對話與手寫日記，下方搜尋框一次翻找過去對話與日記記憶。",
    },
    {
      target: "agent-right-panel",
      title: "長期畫像、記憶與多人格",
      description: "檢視夥伴記住的生活畫像、相處策略，或一鍵切換 Castor / Pollux 與編輯世界觀。",
    },
  ],
  timeline: [
    {
      target: "timeline-events",
      title: "智慧分類時間軸與待辦",
      description: "自動歸類行程，點擊任一事件或待辦即可直接修改。",
    },
    {
      target: "timeline-pomodoro",
      title: "專注番茄鐘",
      description: "啟動專注計時，頭像外緣會同步浮現極細綠色進度環。",
    },
  ],
  habits: [
    {
      target: "habits-heatmap",
      title: "年度習慣熱力圖",
      description: "每天一鍵打卡累積連勝，右側三點選單可編輯或封存習慣。",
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
