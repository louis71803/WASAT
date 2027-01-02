import React from "react";
import { ArrowUpRight, Check, Compass, Target, X } from "lucide-react";
import type { ReviewGoalResponse } from "@/api/goalsTypes";
import type { WeeklyGoalProposal } from "@/api/weeklyReview";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { LIFE_DOMAIN_MAP } from "@/components/goals/goalConstants";

interface WeeklyGoalCheckinCardProps {
  activeGoalsTree: ReviewGoalResponse[];
  proposals: WeeklyGoalProposal[];
  busyIndex: number | null;
  onApplyProposal: (index: number, decision: "approved" | "dismissed") => Promise<void>;
  onOpenGoalsDashboard?: () => void;
}

export const WeeklyGoalCheckinCard: React.FC<WeeklyGoalCheckinCardProps> = ({
  activeGoalsTree,
  proposals,
  busyIndex,
  onApplyProposal,
  onOpenGoalsDashboard,
}) => {
  return (
    <WarmInteractiveCard glowTone="amber" padding="md">
      <div className="space-y-3.5 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-1.5 font-extrabold text-sm text-[var(--wasat-text)]">
              <Target className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
              <span>②-B 🎯 本週目標推進與慢想校準</span>
            </div>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              所有微調提案均已對照慢想自省與年度總結信；僅在你按下「核准套用」後才會更新目標。
            </p>
          </div>
          {onOpenGoalsDashboard && (
            <button
              type="button"
              onClick={onOpenGoalsDashboard}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl border border-[#4F8A6E]/40 bg-[#4F8A6E]/10 hover:bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] font-bold text-[11px]"
            >
              <span>🎯 前往目標追蹤</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {activeGoalsTree.length > 0 && (
          <div className="space-y-2">
            {activeGoalsTree.slice(0, 4).map((root) => {
              const dom = LIFE_DOMAIN_MAP[root.life_domain] ?? LIFE_DOMAIN_MAP.self_growth;
              const children = root.children ?? [];
              const doneCnt = children.filter((c) => c.status === "completed").length;
              return (
                <div
                  key={root.id}
                  className="p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/85 hover:border-[#D97757]/45 transition-colors space-y-1"
                >
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <span className="font-extrabold text-[var(--wasat-text)]">
                      {dom.icon} {root.title}
                    </span>
                    {children.length > 0 && (
                      <span className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                        子行動 {doneCnt}/{children.length}
                      </span>
                    )}
                  </div>
                  {children.slice(0, 3).map((c) => (
                    <div
                      key={c.id}
                      className="pl-3 flex flex-wrap items-center justify-between gap-1 text-[11px] text-[var(--wasat-text-muted)]"
                    >
                      <span className={c.status === "completed" ? "line-through opacity-65" : ""}>
                        ↳ {c.title}
                      </span>
                      {c.linked_habit_summary && (
                        <span className="font-mono text-[10px] text-[#4F8A6E] dark:text-[#6EB08F]">
                          🔥 {c.linked_habit_summary.current_streak}連勝
                          {c.linked_habit_summary.total_target
                            ? ` · ${c.linked_habit_summary.total_progress}/${c.linked_habit_summary.total_target}${c.linked_habit_summary.unit}`
                            : ""}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        )}

        {proposals.length > 0 && (
          <div className="space-y-2 pt-1">
            <div className="text-[11px] font-bold text-[var(--wasat-text-muted)]">
              AI 週度微調提案（需手動核准）：
            </div>
            {proposals.map((p, idx) => (
              <div
                key={`${p.goal_id}-${idx}`}
                className={`p-3 rounded-xl border transition-colors space-y-2 ${
                  p.status === "approved"
                    ? "border-[#4F8A6E]/35 bg-[#4F8A6E]/[0.06]"
                    : p.status === "dismissed"
                    ? "border-[var(--wasat-border)] opacity-55"
                    : "border-[#D97757]/40 bg-[var(--wasat-accent-soft)]/35 hover:border-[#D97757]/60"
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1 min-w-0 flex-1">
                    <div className="font-extrabold text-[var(--wasat-text)]">
                      {p.parent_title ? `${p.parent_title} ↳ ` : ""}
                      {p.goal_title}
                    </div>
                    {p.suggested_note && (
                      <p className="text-[11px] text-[var(--wasat-text)]">{p.suggested_note}</p>
                    )}
                    <div className="p-2 rounded-xl bg-[var(--wasat-surface)] border border-dashed border-[#D4954A]/45 flex items-start gap-1.5 text-[11px] text-[#8F5B1B] dark:text-[#E5AD61]">
                      <Compass className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                      <span>
                        <strong>慢想錨點對照：</strong>
                        {p.anchor_check}
                      </span>
                    </div>
                  </div>

                  {p.status === "pending" ? (
                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        type="button"
                        disabled={busyIndex === idx}
                        onClick={() => void onApplyProposal(idx, "approved")}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-[#4F8A6E] hover:bg-[#3F745B] text-white font-bold shadow-sm disabled:opacity-50"
                      >
                        <Check className="w-3 h-3" />
                        <span>核准套用</span>
                      </button>
                      <button
                        type="button"
                        disabled={busyIndex === idx}
                        onClick={() => void onApplyProposal(idx, "dismissed")}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)] font-semibold"
                      >
                        <X className="w-3 h-3" />
                        <span>略過</span>
                      </button>
                    </div>
                  ) : (
                    <span
                      className={`px-2 py-1 rounded-lg text-[10px] font-bold shrink-0 ${
                        p.status === "approved"
                          ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                          : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)]"
                      }`}
                    >
                      {p.status === "approved" ? "✓ 已核准並寫入歷程" : "已略過"}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </WarmInteractiveCard>
  );
};
