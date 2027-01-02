import React from "react";
import type { GoalAdjustmentEntry, ReviewGoalResponse } from "@/api/goalsTypes";

interface GoalTreeCardPanelsProps {
  goal: ReviewGoalResponse;
  childrenCount: number;
  availableParents: ReviewGoalResponse[];
  showAssign: boolean;
  confirmDel: boolean;
  cascadeDel: boolean;
  showLog: boolean;
  onAssignParent: (parentId: number) => void;
  onChangeCascade: (val: boolean) => void;
  onCancelDelete: () => void;
  onConfirmDelete: () => void;
}

export const GoalTreeCardPanels: React.FC<GoalTreeCardPanelsProps> = ({
  goal,
  childrenCount,
  availableParents,
  showAssign,
  confirmDel,
  cascadeDel,
  showLog,
  onAssignParent,
  onChangeCascade,
  onCancelDelete,
  onConfirmDelete,
}) => {
  const logs: GoalAdjustmentEntry[] = goal.adjustment_log ?? [];

  return (
    <>
      {showAssign && childrenCount === 0 && (
        <div className="p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/60 border border-dashed border-[var(--wasat-border)] flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-bold text-[var(--wasat-text-muted)]">歸屬到母目標：</span>
          {availableParents
            .filter((p) => p.id !== goal.id)
            .map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => onAssignParent(p.id)}
                className="px-2.5 py-1 rounded-lg bg-[var(--wasat-surface)] border border-[var(--wasat-border)] hover:border-[#D97757] text-[11px] font-semibold"
              >
                {p.title}
              </button>
            ))}
        </div>
      )}

      {confirmDel && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 flex flex-wrap items-center justify-between gap-2">
          <div className="space-y-1">
            <div className="font-bold text-rose-700 dark:text-rose-300">
              確認刪除「{goal.title}」？
            </div>
            {childrenCount > 0 && (
              <label className="flex items-center gap-1.5 text-[11px] text-[var(--wasat-text)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={cascadeDel}
                  onChange={(e) => onChangeCascade(e.target.checked)}
                  className="accent-rose-600"
                />
                <span>一併刪除底下 {childrenCount} 個子行動（未勾選則保留為獨立目標）</span>
              </label>
            )}
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={onCancelDelete}
              className="px-2.5 py-1 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[11px]"
            >
              取消
            </button>
            <button
              type="button"
              onClick={onConfirmDelete}
              className="px-2.5 py-1 rounded-lg bg-rose-600 text-white text-[11px] font-bold"
            >
              確認刪除
            </button>
          </div>
        </div>
      )}

      {showLog && logs.length > 0 && (
        <div className="p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/50 border border-[var(--wasat-border)] space-y-1">
          <div className="text-[11px] font-bold text-[var(--wasat-text-muted)]">慢想錨定修正歷程</div>
          {logs
            .slice(-5)
            .reverse()
            .map((entry, idx) => (
              <div key={`${entry.at}-${idx}`} className="text-[11px] text-[var(--wasat-text-muted)]">
                <span className="font-mono">{entry.at.slice(0, 10)}</span> ·{" "}
                <span className="font-semibold text-[var(--wasat-text)]">
                  {entry.actor === "agent" ? "AI 夥伴" : "我"}
                </span>
                ：{entry.reason}
              </div>
            ))}
        </div>
      )}
    </>
  );
};
