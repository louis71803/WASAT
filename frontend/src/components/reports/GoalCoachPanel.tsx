import React, { useMemo, useState } from "react";
import { Check, Sparkles, TreePine, Wand2 } from "lucide-react";
import type {
  GoalCoachChildSuggestion,
  GoalCoachParentSuggestion,
  GoalCoachResponse,
} from "@/api/annualReview";
import { GOAL_NATURE_MAP } from "@/components/goals/goalConstants";

interface GoalCoachPanelProps {
  result: GoalCoachResponse;
  currentTitle: string;
  currentWhyNote: string;
  canSaveTree: boolean;
  onApplyRefined: (parent: GoalCoachParentSuggestion) => void;
  onSaveCoachTree?: (
    parent: GoalCoachParentSuggestion,
    selectedChildren: GoalCoachChildSuggestion[]
  ) => Promise<void>;
}

export const GoalCoachPanel: React.FC<GoalCoachPanelProps> = ({
  result,
  currentTitle,
  currentWhyNote,
  canSaveTree,
  onApplyRefined,
  onSaveCoachTree,
}) => {
  const parentSuggestion: GoalCoachParentSuggestion = useMemo(
    () =>
      result.parent_suggestion ?? {
        title: result.refined_title || currentTitle,
        why_note: result.refined_why_note || currentWhyNote,
        life_domain: "self_growth",
        goal_nature: "milestone",
      },
    [result, currentTitle, currentWhyNote]
  );

  const suggestedChildren: GoalCoachChildSuggestion[] = useMemo(() => {
    if (result.suggested_children && result.suggested_children.length > 0) {
      return result.suggested_children;
    }
    return result.suggested_steps.map((s) => ({
      title: s.title,
      goal_nature: s.goal_nature ?? "milestone",
      goal_type: s.goal_type,
      why_note: s.why_note,
      progress_target: s.progress_target ?? 1,
      suggested_check_in_days: s.suggested_check_in_days,
    }));
  }, [result]);

  const [applied, setApplied] = useState(false);
  const [checkedIdxs, setCheckedIdxs] = useState<Set<number>>(
    () => new Set(suggestedChildren.map((_, i) => i))
  );
  const [savingTree, setSavingTree] = useState(false);

  const toggleIdx = (idx: number) => {
    setCheckedIdxs((prev) => {
      const next = new Set(prev);
      if (next.has(idx)) next.delete(idx);
      else next.add(idx);
      return next;
    });
  };

  const handleSaveTree = async () => {
    if (!onSaveCoachTree || savingTree) return;
    setSavingTree(true);
    try {
      const picked = suggestedChildren.filter((_, idx) => checkedIdxs.has(idx));
      await onSaveCoachTree(parentSuggestion, picked);
    } finally {
      setSavingTree(false);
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

      <div className="p-2.5 rounded-xl border border-dashed border-[#D97757]/40 bg-[var(--wasat-surface)] space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-bold text-[#C46344] dark:text-[#E88D6D]">
            🎯 聚焦母目標（North Star）
          </span>
          <button
            type="button"
            onClick={() => {
              onApplyRefined(parentSuggestion);
              setApplied(true);
            }}
            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-lg text-[11px] font-bold transition ${
              applied
                ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                : "border border-[#D97757]/45 text-[#C46344] dark:text-[#E88D6D] hover:bg-[var(--wasat-accent-soft)]"
            }`}
          >
            {applied ? <Check className="w-3 h-3" /> : <Wand2 className="w-3 h-3" />}
            <span>{applied ? "已套用文字" : "套用至表單"}</span>
          </button>
        </div>
        <div className="text-[12px] text-[var(--wasat-text)] font-extrabold">
          {parentSuggestion.title}
        </div>
        {parentSuggestion.why_note && (
          <div className="text-[11px] text-[var(--wasat-text-muted)] leading-relaxed">
            {parentSuggestion.why_note}
          </div>
        )}
      </div>

      {suggestedChildren.length > 0 && (
        <div className="space-y-1.5">
          <div className="text-[11px] font-bold text-[var(--wasat-text-muted)]">
            勾選要掛在此母目標底下的子行動（不會拆成平級獨立目標）：
          </div>
          <div className="space-y-1.5">
            {suggestedChildren.map((child, idx) => {
              const nat = GOAL_NATURE_MAP[child.goal_nature] ?? GOAL_NATURE_MAP.milestone;
              const checked = checkedIdxs.has(idx);
              return (
                <label
                  key={`${child.title}-${idx}`}
                  className={`p-2.5 rounded-xl border bg-[var(--wasat-surface)] flex items-start gap-2.5 cursor-pointer transition ${
                    checked ? "border-[#4F8A6E]/45" : "border-[var(--wasat-border)] opacity-60"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleIdx(idx)}
                    className="mt-0.5 accent-[#4F8A6E]"
                  />
                  <div className="space-y-0.5 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-bold text-[var(--wasat-text)]">{child.title}</span>
                      <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${nat.badgeCls}`}>
                        {nat.icon} {nat.shortLabel}
                      </span>
                      <span className="text-[10px] text-[var(--wasat-text-muted)]">
                        {child.suggested_check_in_days} 天後回看
                      </span>
                    </div>
                    {child.why_note && (
                      <p className="text-[11px] text-[var(--wasat-text-muted)]">{child.why_note}</p>
                    )}
                  </div>
                </label>
              );
            })}
          </div>
        </div>
      )}

      {canSaveTree && onSaveCoachTree && (
        <button
          type="button"
          disabled={savingTree}
          onClick={() => void handleSaveTree()}
          className="w-full inline-flex items-center justify-center gap-1.5 py-2 rounded-xl bg-[#4F8A6E] hover:bg-[#3F745B] text-white text-xs font-bold shadow-sm disabled:opacity-50"
        >
          <TreePine className="w-3.5 h-3.5" />
          <span>
            {savingTree
              ? "建立母子目標樹中…"
              : `一次原子建立 1 母目標 ＋ ${checkedIdxs.size} 個子行動`}
          </span>
        </button>
      )}
    </div>
  );
};
