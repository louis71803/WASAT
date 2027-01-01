import React, { useState } from "react";
import { Check, Plus, Sparkles, Wand2 } from "lucide-react";
import type { GoalCoachResponse, GoalCoachStep, GoalType } from "@/api/annualReview";
import { normalizeGoalCategoryLabel } from "@/components/reports/AnnualSynthesisCard";

const STEP_TYPE_LABEL: Record<GoalType, string> = {
  annual_goal: "年度目標",
  monthly_experiment: "下月小實驗",
  keep_practice: "保留做法",
};

interface GoalCoachPanelProps {
  result: GoalCoachResponse;
  currentTitle: string;
  currentWhyNote: string;
  onApplyRefined: (title: string, whyNote: string) => void;
  onQuickAddStep: (step: GoalCoachStep) => Promise<void>;
}

export const GoalCoachPanel: React.FC<GoalCoachPanelProps> = ({
  result,
  currentTitle,
  currentWhyNote,
  onApplyRefined,
  onQuickAddStep,
}) => {
  const [applied, setApplied] = useState(false);
  const [addedSteps, setAddedSteps] = useState<Set<number>>(new Set());
  const [busyIdx, setBusyIdx] = useState<number | null>(null);

  const hasRefinedDiff =
    (result.refined_title.trim() && result.refined_title.trim() !== currentTitle.trim()) ||
    (result.refined_why_note.trim() && result.refined_why_note.trim() !== currentWhyNote.trim());

  const handleApply = () => {
    onApplyRefined(result.refined_title, result.refined_why_note);
    setApplied(true);
  };

  const handleAddStep = async (idx: number, step: GoalCoachStep) => {
    if (addedSteps.has(idx) || busyIdx !== null) return;
    setBusyIdx(idx);
    try {
      await onQuickAddStep({
        ...step,
        category: normalizeGoalCategoryLabel(step.category),
      });
      setAddedSteps((prev) => new Set(prev).add(idx));
    } finally {
      setBusyIdx(null);
    }
  };

  return (
    <div className="p-3.5 rounded-2xl border border-[#D97757]/35 bg-[var(--wasat-accent-soft)]/35 space-y-3 text-xs">
      <div className="flex items-start gap-2">
        <Sparkles className="w-4 h-4 shrink-0 mt-0.5 text-[#D97757] dark:text-[#E88D6D]" />
        <p className="text-[12px] leading-relaxed text-[var(--wasat-text)] font-medium">
          {result.coach_comment}
        </p>
      </div>

      {hasRefinedDiff && (
        <div className="p-2.5 rounded-xl border border-dashed border-[#D97757]/35 bg-[var(--wasat-surface)] space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-bold text-[#C46344] dark:text-[#E88D6D]">
              潤飾文字建議（不覆蓋原意）
            </span>
            <button
              type="button"
              onClick={handleApply}
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-bold transition ${
                applied
                  ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                  : "bg-[#D97757] hover:bg-[#C46344] text-white"
              }`}
            >
              {applied ? <Check className="w-3 h-3" /> : <Wand2 className="w-3 h-3" />}
              <span>{applied ? "已套用" : "套用潤飾文字"}</span>
            </button>
          </div>
          <div className="text-[11px] text-[var(--wasat-text)] font-semibold">
            {result.refined_title}
          </div>
          {result.refined_why_note && (
            <div className="text-[11px] text-[var(--wasat-text-muted)] leading-relaxed">
              {result.refined_why_note}
            </div>
          )}
        </div>
      )}

      {result.suggested_steps.length > 0 && (
        <div className="space-y-1.5">
          <div className="text-[11px] font-bold text-[var(--wasat-text-muted)]">
            拆解成 100% 自己可控的小行動（一鍵直接加入第三層清單）：
          </div>
          <div className="space-y-1.5">
            {result.suggested_steps.map((step, idx) => {
              const isAdded = addedSteps.has(idx);
              const isBusy = busyIdx === idx;
              return (
                <div
                  key={`${step.title}-${idx}`}
                  className="p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] flex items-start justify-between gap-2.5"
                >
                  <div className="space-y-0.5 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-bold text-[var(--wasat-text)]">{step.title}</span>
                      <span className="px-1.5 py-0.5 rounded bg-[var(--wasat-surface-muted)] text-[10px] text-[var(--wasat-text-muted)] font-semibold">
                        {STEP_TYPE_LABEL[step.goal_type] ?? step.goal_type} · {step.suggested_check_in_days} 天後回看
                      </span>
                    </div>
                    {step.why_note && (
                      <p className="text-[11px] text-[var(--wasat-text-muted)] leading-relaxed">
                        {step.why_note}
                      </p>
                    )}
                  </div>
                  {isAdded ? (
                    <span className="shrink-0 inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] text-[11px] font-bold">
                      <Check className="w-3 h-3" />
                      <span>已加入清單</span>
                    </span>
                  ) : (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void handleAddStep(idx, step)}
                      className="shrink-0 inline-flex items-center gap-1 px-2 py-1 rounded-lg border border-[#4F8A6E]/45 bg-[#4F8A6E]/10 hover:bg-[#4F8A6E]/20 text-[#4F8A6E] dark:text-[#6EB08F] text-[11px] font-bold transition disabled:opacity-50"
                    >
                      <Plus className="w-3 h-3" />
                      <span>{isBusy ? "加入中…" : "直接加入清單"}</span>
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
