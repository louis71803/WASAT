import React, { useEffect, useMemo, useRef, useState } from "react";
import { BookOpen, Check, ChevronDown, ChevronUp, Lightbulb, Sparkles } from "lucide-react";
import {
  annualReviewApi,
  type AnnualQuestionItem,
  type AnnualQuestionsCatalogResponse,
  type AnnualReviewResponse,
} from "@/api/annualReview";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface AnnualQuestionsWorkshopProps {
  year: number;
  catalog: AnnualQuestionsCatalogResponse | null;
  answers: Record<string, string>;
  questionClues: Record<string, string[]>;
  reflectionSynthesisMd: string;
  selectedPersonaId: number | null;
  onReviewUpdated: (next: AnnualReviewResponse) => void;
}

export const AnnualQuestionsWorkshop: React.FC<AnnualQuestionsWorkshopProps> = ({
  year,
  catalog,
  answers,
  questionClues,
  reflectionSynthesisMd,
  selectedPersonaId,
  onReviewUpdated,
}) => {
  const [activeTab, setActiveTab] = useState<string>("starter");
  const [localAnswers, setLocalAnswers] = useState<Record<string, string>>(answers);
  const [showClues, setShowClues] = useState(false);
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved">("idle");
  const [synthesizing, setSynthesizing] = useState(false);
  const [synthError, setSynthError] = useState<string | null>(null);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    setLocalAnswers(answers);
  }, [answers, year]);

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    };
  }, []);

  const answeredCount = useMemo(
    () => Object.values(localAnswers).filter((v) => v.trim().length > 0).length,
    [localAnswers]
  );

  const visibleItems = useMemo(() => {
    if (!catalog) return { example: "", clues: [] as string[], questions: [] as AnnualQuestionItem[] };
    const allQuestions = catalog.groups.flatMap((g) => g.questions);
    if (activeTab === "starter") {
      const starterSet = new Set(catalog.starter_question_ids);
      const clues = Object.values(questionClues).flat().slice(0, 5);
      return {
        example: "從這 6 題挑有感覺的寫起就夠了，每題寫 1–2 句也能幫明年定出清晰方向。",
        clues,
        questions: allQuestions.filter((q) => starterSet.has(q.id)),
      };
    }
    if (activeTab === "answered") {
      return {
        example: "這裡收錄你已經寫下的所有慢想紀錄，隨時可回來補充或交給夥伴提煉線索。",
        clues: [],
        questions: allQuestions.filter((q) => (localAnswers[q.id] ?? "").trim().length > 0),
      };
    }
    const grp = catalog.groups.find((g) => g.group_id === activeTab);
    return {
      example: grp?.starter_example ?? "",
      clues: questionClues[activeTab] ?? [],
      questions: grp?.questions ?? [],
    };
  }, [catalog, activeTab, questionClues, localAnswers]);

  const persistSingle = async (questionId: string, text: string) => {
    setSaveState("saving");
    try {
      const updated = await annualReviewApi.saveAnswers(year, [
        { question_id: questionId, answer_md: text },
      ]);
      onReviewUpdated(updated);
      setSaveState("saved");
    } catch {
      setSaveState("idle");
    }
  };

  const handleAnswerChange = (questionId: string, nextVal: string) => {
    setLocalAnswers((prev) => ({ ...prev, [questionId]: nextVal }));
    setSaveState("idle");
    if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    timerRef.current = window.setTimeout(() => {
      void persistSingle(questionId, nextVal);
    }, 1200);
  };

  const handleBlur = (questionId: string) => {
    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
      timerRef.current = null;
    }
    const val = localAnswers[questionId] ?? "";
    if (val.trim() !== (answers[questionId] ?? "").trim()) {
      void persistSingle(questionId, val);
    }
  };

  const handleSynthesize = async () => {
    setSynthesizing(true);
    setSynthError(null);
    try {
      const updated = await annualReviewApi.synthesizeReflections(year, selectedPersonaId);
      onReviewUpdated(updated);
    } catch (err) {
      setSynthError(err instanceof Error ? err.message : "提煉失敗，請確認至少寫完一題。");
    } finally {
      setSynthesizing(false);
    }
  };

  return (
    <WarmInteractiveCard glowTone="amber" padding="md">
      <div className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
              <BookOpen className="w-4 h-4 text-[#D4954A] dark:text-[#E0A95C]" />
              <span>第二層：慢想自省工作坊（完全選填）</span>
            </div>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              全部題目皆為選填，挑 3–6 題有感覺的寫就好，留白也完全沒關係；重新生成 AI 年報不會蓋掉你的文字。
            </p>
          </div>

          <div className="flex items-center gap-2 text-xs">
            {saveState === "saving" && (
              <span className="text-[11px] text-[var(--wasat-text-muted)]">自動儲存中…</span>
            )}
            {saveState === "saved" && (
              <span className="flex items-center gap-1 text-[11px] text-[#4F8A6E] dark:text-[#6EB08F] font-semibold">
                <Check className="w-3 h-3" />
                <span>已自動儲存</span>
              </span>
            )}
            <span className="px-2.5 py-1 rounded-full bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] font-bold text-[11px]">
              已寫 {answeredCount} 題
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <button
            type="button"
            onClick={() => setActiveTab("starter")}
            className={`px-3 py-1.5 rounded-xl font-bold transition ${
              activeTab === "starter"
                ? "bg-[#D97757] text-white shadow-sm"
                : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            }`}
          >
            新手 6 題入門
          </button>
          {(catalog?.groups ?? []).map((g, idx) => (
            <button
              key={g.group_id}
              type="button"
              onClick={() => setActiveTab(g.group_id)}
              className={`px-3 py-1.5 rounded-xl font-bold transition ${
                activeTab === g.group_id
                  ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D]"
                  : "bg-[var(--wasat-surface-muted)]/60 text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              第 {idx + 1} 組
            </button>
          ))}
          <button
            type="button"
            onClick={() => setActiveTab("answered")}
            className={`px-3 py-1.5 rounded-xl font-bold transition ${
              activeTab === "answered"
                ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                : "bg-[var(--wasat-surface-muted)]/60 text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            }`}
          >
            僅看已寫 ({answeredCount})
          </button>
        </div>

        {visibleItems.example && (
          <div className="p-3 rounded-2xl bg-[var(--wasat-surface-muted)]/50 border border-dashed border-[var(--wasat-border)] text-xs text-[var(--wasat-text-muted)] space-y-2">
            <div>{visibleItems.example}</div>
            {visibleItems.clues.length > 0 && (
              <div>
                <button
                  type="button"
                  onClick={() => setShowClues((p) => !p)}
                  className="inline-flex items-center gap-1 font-bold text-[#D97757] dark:text-[#E88D6D]"
                >
                  <Lightbulb className="w-3.5 h-3.5" />
                  <span>0-Token 系統記憶線索（防失憶小抄）</span>
                  {showClues ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                </button>
                {showClues && (
                  <ul className="mt-1.5 space-y-1 pl-4 list-disc text-[11px] text-[var(--wasat-text)]">
                    {visibleItems.clues.map((c, idx) => (
                      <li key={idx}>{c}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>
        )}

        {visibleItems.questions.length === 0 ? (
          <div className="p-6 text-center text-xs text-[var(--wasat-text-muted)]">
            尚無已填寫題目，可切回「新手 6 題入門」隨性挑題書寫。
          </div>
        ) : (
          <div className="space-y-3">
            {visibleItems.questions.map((q) => (
              <div
                key={q.id}
                className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] space-y-2 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="font-mono font-extrabold text-[#D97757] dark:text-[#E88D6D] mr-1.5">
                      {q.id}
                    </span>
                    <span className="font-bold text-[var(--wasat-text)]">{q.title}</span>
                  </div>
                  {q.is_starter && (
                    <span className="shrink-0 px-2 py-0.5 rounded-md bg-[var(--wasat-accent-soft)] text-[10px] font-bold text-[#C46344] dark:text-[#E88D6D]">
                      入門推薦
                    </span>
                  )}
                </div>
                <p className="text-[11px] text-[var(--wasat-text-muted)]">{q.hint}</p>
                <textarea
                  rows={3}
                  value={localAnswers[q.id] ?? ""}
                  onChange={(e) => handleAnswerChange(q.id, e.target.value)}
                  onBlur={() => handleBlur(q.id)}
                  placeholder="自由書寫你的想法（離開輸入框或暫停 1.2 秒自動儲存）…"
                  className="w-full px-3 py-2 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/30 text-[var(--wasat-text)] leading-relaxed outline-none focus:border-[#D97757] resize-y"
                />
              </div>
            ))}
          </div>
        )}

        <div className="pt-2 border-t border-dashed border-[var(--wasat-border)] space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs text-[var(--wasat-text-muted)]">
              寫完幾題後，可請夥伴幫你從自己的字裡行間抓出反覆出現的線索與下一步：
            </span>
            <button
              type="button"
              disabled={answeredCount === 0 || synthesizing}
              onClick={() => void handleSynthesize()}
              className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold shadow-sm disabled:opacity-45"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{synthesizing ? "夥伴提煉中…" : "請夥伴提煉線索與下一步"}</span>
            </button>
          </div>

          {synthError && (
            <div className="text-xs font-semibold text-rose-600 dark:text-rose-400">{synthError}</div>
          )}

          {reflectionSynthesisMd && (
            <div className="p-4 rounded-2xl border border-[#D97757]/30 bg-[var(--wasat-accent-soft)]/35 space-y-2">
              <div className="text-xs font-extrabold text-[#C46344] dark:text-[#E88D6D]">
                夥伴提煉線索與下一步
              </div>
              <SimpleMarkdown
                content={reflectionSynthesisMd}
                className="space-y-2 text-[13px] leading-relaxed text-[var(--wasat-text)]"
              />
            </div>
          )}
        </div>
      </div>
    </WarmInteractiveCard>
  );
};
