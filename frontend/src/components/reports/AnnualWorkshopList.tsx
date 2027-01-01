import React from "react";
import { ChevronDown, ChevronUp, Lightbulb } from "lucide-react";
import type { AnnualQuestionItem } from "@/api/annualReview";

interface AnnualWorkshopListProps {
  example: string;
  clues: string[];
  questions: AnnualQuestionItem[];
  localAnswers: Record<string, string>;
  showClues: boolean;
  onToggleClues: () => void;
  onAnswerChange: (questionId: string, nextVal: string) => void;
  onAnswerBlur: (questionId: string) => void;
}

export const AnnualWorkshopList: React.FC<AnnualWorkshopListProps> = ({
  example,
  clues,
  questions,
  localAnswers,
  showClues,
  onToggleClues,
  onAnswerChange,
  onAnswerBlur,
}) => (
  <>
    {example && (
      <div className="p-3 rounded-2xl bg-[var(--wasat-surface-muted)]/50 border border-dashed border-[var(--wasat-border)] text-xs text-[var(--wasat-text-muted)] space-y-2">
        <div>{example}</div>
        {clues.length > 0 && (
          <div>
            <button
              type="button"
              onClick={onToggleClues}
              className="inline-flex items-center gap-1 font-bold text-[#D97757] dark:text-[#E88D6D]"
            >
              <Lightbulb className="w-3.5 h-3.5" />
              <span>0-Token 系統記憶線索（防失憶小抄）</span>
              {showClues ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            </button>
            {showClues && (
              <ul className="mt-1.5 space-y-1 pl-4 list-disc text-[11px] text-[var(--wasat-text)]">
                {clues.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    )}

    {questions.length === 0 ? (
      <div className="p-6 text-center text-xs text-[var(--wasat-text-muted)]">
        尚無已填寫題目，可切回「🌟 精選 4 題入門」隨性挑題書寫。
      </div>
    ) : (
      <div className="space-y-3">
        {questions.map((q) => (
          <div
            key={q.id}
            className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] space-y-2 text-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="font-mono font-extrabold text-[#D97757] dark:text-[#E88D6D] mr-1.5">
                  {q.id.replace(/^A/, "")}
                </span>
                <span className="font-bold text-[var(--wasat-text)]">{q.title}</span>
              </div>
              {q.is_starter && (
                <span className="shrink-0 px-2 py-0.5 rounded-md bg-[var(--wasat-accent-soft)] text-[10px] font-bold text-[#C46344] dark:text-[#E88D6D]">
                  🌟 精選
                </span>
              )}
            </div>
            <p className="text-[11px] text-[var(--wasat-text-muted)]">{q.hint}</p>
            <textarea
              rows={3}
              value={localAnswers[q.id] ?? ""}
              onChange={(e) => onAnswerChange(q.id, e.target.value)}
              onBlur={() => onAnswerBlur(q.id)}
              placeholder="自由書寫你的想法（離開輸入框自動儲存）…"
              className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/30 text-[var(--wasat-text)] leading-relaxed outline-none focus:border-[#D97757] resize-y"
            />
          </div>
        ))}
      </div>
    )}
  </>
);
