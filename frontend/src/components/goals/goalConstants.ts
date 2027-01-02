import type { GoalNature, GoalStatus, LifeDomain, ReviewGoalResponse } from "@/api/goalsTypes";
import type { WarmSelectOption } from "@/components/common/WarmSelect";

export interface DomainMeta {
  value: LifeDomain;
  label: string;
  icon: string;
  badgeCls: string;
}

export const LIFE_DOMAIN_LIST: readonly DomainMeta[] = [
  {
    value: "career_study",
    label: "職涯與學業",
    icon: "💼",
    badgeCls: "bg-[#D97757]/12 text-[#B8593B] dark:text-[#E88D6D]",
  },
  {
    value: "finance_assets",
    label: "財務與資產",
    icon: "💰",
    badgeCls: "bg-[#D4954A]/15 text-[#A46B22] dark:text-[#E5AD61]",
  },
  {
    value: "health_energy",
    label: "健康與體態",
    icon: "🏃",
    badgeCls: "bg-[#4F8A6E]/14 text-[#3B6F56] dark:text-[#6EB08F]",
  },
  {
    value: "self_growth",
    label: "自我成長與技能",
    icon: "📚",
    badgeCls: "bg-[#8A6E4F]/14 text-[#6B5339] dark:text-[#D1B593]",
  },
  {
    value: "relationships",
    label: "人際與家庭",
    icon: "🤝",
    badgeCls: "bg-[#C86D7B]/14 text-[#A44A58] dark:text-[#E3939F]",
  },
  {
    value: "lifestyle_mind",
    label: "休閒與心靈",
    icon: "🌿",
    badgeCls: "bg-[#5D8783]/14 text-[#3E6460] dark:text-[#84B3AE]",
  },
];

export const LIFE_DOMAIN_MAP: Record<LifeDomain, DomainMeta> = Object.fromEntries(
  LIFE_DOMAIN_LIST.map((d) => [d.value, d])
) as Record<LifeDomain, DomainMeta>;

export const LIFE_DOMAIN_OPTIONS: WarmSelectOption[] = LIFE_DOMAIN_LIST.map((d) => ({
  value: d.value,
  label: `${d.icon} ${d.label}`,
}));

export interface NatureMeta {
  value: GoalNature;
  label: string;
  shortLabel: string;
  icon: string;
  badgeCls: string;
}

export const GOAL_NATURE_LIST: readonly NatureMeta[] = [
  {
    value: "milestone",
    label: "里程碑型（階段交付）",
    shortLabel: "里程碑",
    icon: "🏁",
    badgeCls: "bg-[#D97757]/12 text-[#C46344] dark:text-[#E88D6D]",
  },
  {
    value: "habit",
    label: "習慣型（長期打卡）",
    shortLabel: "習慣",
    icon: "🔥",
    badgeCls: "bg-[#4F8A6E]/14 text-[#4F8A6E] dark:text-[#6EB08F]",
  },
  {
    value: "exploration",
    label: "體驗／探索型（嘗試次數）",
    shortLabel: "探索",
    icon: "🧭",
    badgeCls: "bg-[#D4954A]/15 text-[#A46B22] dark:text-[#E5AD61]",
  },
];

export const GOAL_NATURE_MAP: Record<GoalNature, NatureMeta> = Object.fromEntries(
  GOAL_NATURE_LIST.map((n) => [n.value, n])
) as Record<GoalNature, NatureMeta>;

export const GOAL_NATURE_OPTIONS: WarmSelectOption[] = GOAL_NATURE_LIST.map((n) => ({
  value: n.value,
  label: `${n.icon} ${n.label}`,
}));

export const GOAL_STATUS_BADGE: Record<GoalStatus, { label: string; cls: string }> = {
  active: { label: "進行中", cls: "bg-[#D97757]/15 text-[#C46344] dark:text-[#E88D6D]" },
  completed: { label: "已完成", cls: "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]" },
  adjusted: { label: "已調整", cls: "bg-[#D4954A]/18 text-[#A46B22] dark:text-[#E5AD61]" },
  dropped: {
    label: "已放下",
    cls: "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)]",
  },
};

export function nestFlatGoals(flat: ReviewGoalResponse[]): ReviewGoalResponse[] {
  const map = new Map<number, ReviewGoalResponse>();
  for (const g of flat) {
    map.set(g.id, { ...g, children: [] });
  }
  const roots: ReviewGoalResponse[] = [];
  for (const g of flat) {
    const node = map.get(g.id);
    if (!node) continue;
    if (node.parent_goal_id !== null && map.has(node.parent_goal_id)) {
      map.get(node.parent_goal_id)?.children?.push(node);
    } else {
      roots.push(node);
    }
  }
  return roots;
}
