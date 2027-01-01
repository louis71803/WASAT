import type { WarmSelectOption } from "@/components/common/WarmSelect";

export const GOAL_TYPE_OPTIONS: WarmSelectOption[] = [
  { value: "annual_goal", label: "年度核心目標" },
  { value: "monthly_experiment", label: "下月最小實驗" },
  { value: "keep_practice", label: "保留好做法" },
];

export const GOAL_CATEGORY_OPTIONS: WarmSelectOption[] = [
  { value: "工作與學習", label: "工作與學習" },
  { value: "運動與健康", label: "運動與健康" },
  { value: "財務理財", label: "財務理財" },
  { value: "人際與關係", label: "人際與關係" },
  { value: "留學與行政", label: "留學與行政" },
  { value: "生活與日常", label: "生活與日常" },
  { value: "自我成長", label: "自我成長" },
];

export const GOAL_STATUS_OPTIONS: WarmSelectOption[] = [
  { value: "active", label: "進行中" },
  { value: "completed", label: "已完成" },
  { value: "adjusted", label: "已調整方向" },
  { value: "dropped", label: "主動放下" },
];

export const GOAL_MISS_REASON_OPTIONS: WarmSelectOption[] = [
  { value: "", label: "無 / 尚未歸因" },
  { value: "optimistic", label: "預估太樂觀" },
  { value: "priority", label: "優先級錯置" },
  { value: "external", label: "外部變動" },
  { value: "adjusted", label: "主動調整方向" },
];

export function computeCheckInDate(days: number): string {
  const dt = new Date();
  dt.setDate(dt.getDate() + Math.max(7, days));
  return dt.toISOString().slice(0, 10);
}
