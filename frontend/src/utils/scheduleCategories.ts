import type { WarmSelectOption } from "@/components/common/WarmSelect";

export const STANDARD_SCHEDULE_CATEGORIES = [
  "學習與研究",
  "工作與開發",
  "社團與聚會",
  "運動健身",
  "留學與行政",
  "生活與日常",
  "休閒娛樂",
] as const;

export const UNCATEGORIZED_VALUE = "general";
export const CUSTOM_CATEGORY_SENTINEL = "__custom__";

const GENERIC_KEYS = new Set(["", "general", "default", "none", "other", "未分類"]);

export function formatScheduleCategory(raw?: string | null): string {
  const trimmed = (raw ?? "").trim();
  const lower = trimmed.toLowerCase();
  if (GENERIC_KEYS.has(lower)) return "未分類";
  if (lower === "focus") return "專注番茄鐘";
  return trimmed;
}

export function normalizeCategoryForSelect(raw?: string | null): string {
  const trimmed = (raw ?? "").trim();
  if (!trimmed || GENERIC_KEYS.has(trimmed.toLowerCase())) {
    return UNCATEGORIZED_VALUE;
  }
  return trimmed;
}

export function buildScheduleCategoryOptions(currentValue: string): WarmSelectOption[] {
  const options: WarmSelectOption[] = STANDARD_SCHEDULE_CATEGORIES.map((cat) => ({
    value: cat,
    label: cat,
  }));
  options.push({ value: UNCATEGORIZED_VALUE, label: "未分類" });

  const normalized = normalizeCategoryForSelect(currentValue);
  const isStandard = (STANDARD_SCHEDULE_CATEGORIES as readonly string[]).includes(normalized);
  if (normalized !== UNCATEGORIZED_VALUE && !isStandard) {
    options.push({ value: normalized, label: normalized });
  }

  options.push({ value: CUSTOM_CATEGORY_SENTINEL, label: "✏️ 自訂分類名稱…" });
  return options;
}
