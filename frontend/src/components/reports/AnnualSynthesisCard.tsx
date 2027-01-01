import React, { useEffect, useState } from "react";
import { Check, Plus, Sparkles } from "lucide-react";
import type { ActionSuggestionItem, GoalType } from "@/api/annualReview";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";

const GOAL_TYPE_BADGE: Record<GoalType, string> = {
  annual_goal: "年度目標",
  monthly_experiment: "下月實驗",
  keep_practice: "保留做法",
};

const CATEGORY_MAP: Record<string, string> = {
  work_study: "工作與學習",
  health: "運動與健康",
  relationships: "人際與關係",
  finance: "財務理財",
  self_growth: "自我成長",
  life: "生活與日常",
};

export function normalizeGoalCategoryLabel(raw: string): string {
  const key = raw.trim().toLowerCase();
  return CATEGORY_MAP[key] ?? (raw.trim() || "自我成長");
}

interface AnnualSynthesisCardProps {
  synthesisMd: string;
  actionSuggestions: ActionSuggestionItem[];
  onAdoptSuggestion: (item: ActionSuggestionItem) => Promise<void>;
}

export const AnnualSynthesisCard: React.FC<AnnualSynthesisCardProps> = ({
  synthesisMd,
  actionSuggestions,
  onAdoptSuggestion,
}) => {
  const [adoptedIdx, setAdoptedIdx] = useState<Set<number>>(new Set());
  const [busyIdx, setBusyIdx] = useState<number | null>(null);

  useEffect(() => {
    setAdoptedIdx(new Set());
  }, [synthesisMd]);

  if (!synthesisMd) return null;

  const handleAdopt = async (idx: number, item: ActionSuggestionItem) => {
    if (adoptedIdx.has(idx) || busyIdx !== null) return;
    setBusyIdx(idx);
    try {
      await onAdoptSuggestion({ ...item, category: normalizeGoalCategoryLabel(item.category) });
      setAdoptedIdx((prev) => new Set(prev).add(idx));
    } finally {
      setBusyIdx(null);
    }
  };

  return (
    <div className="p-4 rounded-2xl border border-[#D97757]/30 bg-[var(--wasat-accent-soft)]/35 space-y-3">
      <div className="flex items-center gap-1.5 text-xs font-extrabold text-[#C46344] dark:text-[#E88D6D]">
        <Sparkles className="w-3.5 h-3.5" />
        <span>夥伴提煉線索與下一步</span>
      </div>
      <SimpleMarkdown
        content={synthesisMd}
        className="space-y-2 text-[13px] leading-relaxed text-[var(--wasat-text)]"
      />
      {actionSuggestions.length > 0 && (
        <div className="pt-2.5 border-t border-dashed border-[#D97757]/25 space-y-2">
          <div className="text-[11px] font-bold text-[var(--wasat-text-muted)]">
            可一鍵採納的輕量下一步（直接加入第三層目標清單，不中斷閱讀）：
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {actionSuggestions.map((item, idx) => {
              const isAdopted = adoptedIdx.has(idx);
              const isBusy = busyIdx === idx;
              return (
                <div
                  key={`${item.title}-${idx}`}
                  className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] flex flex-col justify-between gap-2 text-xs"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-extrabold text-[var(--wasat-text)]">{item.title}</span>
                      <span className="px-1.5 py-0.5 rounded-md bg-[var(--wasat-surface-muted)] text-[10px] font-semibold text-[var(--wasat-text-muted)]">
                        {GOAL_TYPE_BADGE[item.goal_type] ?? item.goal_type} · {normalizeGoalCategoryLabel(item.category)}
                      </span>
                    </div>
                    {item.why_note && <p className="text-[11px] text-[var(--wasat-text-muted)] leading-relaxed">{item.why_note}</p>}
                  </div>
                  <div className="flex justify-end">
                    {isAdopted ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] text-[11px] font-bold">
                        <Check className="w-3 h-3" />
                        <span>已加入</span>
                      </span>
                    ) : (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleAdopt(idx, item)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl border border-[#D97757]/45 bg-[var(--wasat-accent-soft)]/70 hover:bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] text-[11px] font-bold transition disabled:opacity-50"
                      >
                        <Plus className="w-3 h-3" />
                        <span>{isBusy ? "加入中…" : "加入第三層目標"}</span>
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
