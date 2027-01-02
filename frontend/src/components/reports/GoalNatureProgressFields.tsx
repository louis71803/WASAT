import React from "react";
import type { GoalNature, LifeDomain, ReviewGoalResponse } from "@/api/goalsTypes";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { GOAL_NATURE_OPTIONS, LIFE_DOMAIN_OPTIONS } from "@/components/goals/goalConstants";

interface GoalNatureProgressFieldsProps {
  lifeDomain: LifeDomain;
  goalNature: GoalNature;
  parentGoalId: string;
  progressCurrent: number;
  progressTarget: number;
  parentOptions: ReviewGoalResponse[];
  selfGoalId?: number | null;
  hasChildren?: boolean;
  onChangeLifeDomain: (v: LifeDomain) => void;
  onChangeGoalNature: (v: GoalNature) => void;
  onChangeParentGoalId: (v: string) => void;
  onChangeProgressCurrent: (v: number) => void;
  onChangeProgressTarget: (v: number) => void;
}

export const GoalNatureProgressFields: React.FC<GoalNatureProgressFieldsProps> = ({
  lifeDomain,
  goalNature,
  parentGoalId,
  progressCurrent,
  progressTarget,
  parentOptions,
  selfGoalId = null,
  hasChildren = false,
  onChangeLifeDomain,
  onChangeGoalNature,
  onChangeParentGoalId,
  onChangeProgressCurrent,
  onChangeProgressTarget,
}) => {
  const validParents: WarmSelectOption[] = [
    { value: "", label: "無（作為頂層母目標 North Star）" },
    ...parentOptions
      .filter((p) => p.id !== selfGoalId && p.parent_goal_id === null)
      .map((p) => ({ value: String(p.id), label: `↳ 歸屬：${p.title}` })),
  ];

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="space-y-1">
          <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">6 大人生領域</span>
          <WarmSelect
            value={lifeDomain}
            options={LIFE_DOMAIN_OPTIONS}
            onChange={(v) => onChangeLifeDomain(v as LifeDomain)}
            className="w-full"
          />
        </div>
        <div className="space-y-1">
          <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">執行性質</span>
          <WarmSelect
            value={goalNature}
            options={GOAL_NATURE_OPTIONS}
            onChange={(v) => onChangeGoalNature(v as GoalNature)}
            className="w-full"
          />
        </div>
      </div>

      {!hasChildren && parentOptions.length > 0 && (
        <div className="space-y-1">
          <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
            母目標歸屬（最多兩層：母目標 → 子行動）
          </span>
          <WarmSelect
            value={parentGoalId}
            options={validParents}
            onChange={onChangeParentGoalId}
            className="w-full"
          />
        </div>
      )}

      {(goalNature === "exploration" || goalNature === "milestone") && (
        <div className="grid grid-cols-2 gap-3">
          <label className="block space-y-1">
            <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
              {goalNature === "exploration" ? "已嘗試次數" : "目前進度"}
            </span>
            <input
              type="number"
              min={0}
              value={progressCurrent}
              onChange={(e) => onChangeProgressCurrent(Math.max(0, Number(e.target.value) || 0))}
              className="w-full px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
            />
          </label>
          <label className="block space-y-1">
            <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
              {goalNature === "exploration" ? "目標體驗次數" : "目標總進度（預設 1）"}
            </span>
            <input
              type="number"
              min={1}
              value={progressTarget}
              onChange={(e) => onChangeProgressTarget(Math.max(1, Number(e.target.value) || 1))}
              className="w-full px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
            />
          </label>
        </div>
      )}
    </div>
  );
};
