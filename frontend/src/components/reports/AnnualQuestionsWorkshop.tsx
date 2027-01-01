import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BookOpen, Check, Sparkles } from "lucide-react";
import {
  annualReviewApi,
  type ActionSuggestionItem,
  type AnnualQuestionItem,
  type AnnualQuestionsCatalogResponse,
  type AnnualReviewResponse,
  type ReviewGoalResponse,
} from "@/api/annualReview";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { AnnualSynthesisCard } from "@/components/reports/AnnualSynthesisCard";
import { AnnualWorkshopList } from "@/components/reports/AnnualWorkshopList";

interface AnnualQuestionsWorkshopProps {
  year: number;
  catalog: AnnualQuestionsCatalogResponse | null;
  answers: Record<string, string>;
  questionClues: Record<string, string[]>;
  reflectionSynthesisMd: string;
  actionSuggestions: ActionSuggestionItem[];
  selectedPersonaId: number | null;
  onReviewUpdated: (next: AnnualReviewResponse) => void;
  onGoalAdopted: (goal: ReviewGoalResponse) => void;
}

function shortGroupLabel(title: string): string {
  const parts = title.split("、");
  return parts.length > 1 ? parts[1] : title;
}

export const AnnualQuestionsWorkshop: React.FC<AnnualQuestionsWorkshopProps> = ({
  year,
  catalog,
  answers,
  questionClues,
  reflectionSynthesisMd,
  actionSuggestions,
  selectedPersonaId,
  onReviewUpdated,
  onGoalAdopted,
}) => {
  const [activeTab, setActiveTab] = useState<string>("starter");
  const [localAnswers, setLocalAnswers] = useState<Record<string, string>>(answers);
  const [showClues, setShowClues] = useState(false);
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved">("idle");
  const [synthesizing, setSynthesizing] = useState(false);
  const [synthError, setSynthError] = useState<string | null>(null);
  const localRef = useRef<Record<string, string>>(answers);
  const savedRef = useRef<Record<string, string>>(answers);
  const yearRef = useRef<number>(year);

  useEffect(() => {
    if (yearRef.current !== year) {
      yearRef.current = year;
      localRef.current = answers;
      savedRef.current = answers;
      setLocalAnswers(answers);
      return;
    }
    const prevSaved = savedRef.current;
    const merged: Record<string, string> = { ...localRef.current };
    for (const [qid, val] of Object.entries(answers)) {
      if ((localRef.current[qid] ?? "").trim() === (prevSaved[qid] ?? "").trim()) merged[qid] = val;
    }
    savedRef.current = answers;
    localRef.current = merged;
    setLocalAnswers(merged);
  }, [answers, year]);

  const flushDirtyAnswers = useCallback(
    async (onlyQuestionId?: string) => {
      const current = localRef.current;
      const saved = savedRef.current;
      const keys = onlyQuestionId ? [onlyQuestionId] : Object.keys(current);
      const dirty = keys
        .filter((qid) => (current[qid] ?? "").trim() !== (saved[qid] ?? "").trim())
        .map((qid) => ({ question_id: qid, answer_md: current[qid] ?? "" }));
      if (dirty.length === 0) return;

      setSaveState("saving");
      try {
        const updated = await annualReviewApi.saveAnswers(yearRef.current, dirty);
        savedRef.current = updated.answers;
        onReviewUpdated(updated);
        setSaveState("saved");
      } catch {
        setSaveState("idle");
      }
    },
    [onReviewUpdated]
  );

  useEffect(() => {
    return () => {
      const dirty = Object.keys(localRef.current)
        .filter((qid) => (localRef.current[qid] ?? "").trim() !== (savedRef.current[qid] ?? "").trim())
        .map((qid) => ({ question_id: qid, answer_md: localRef.current[qid] ?? "" }));
      if (dirty.length > 0) void annualReviewApi.saveAnswers(yearRef.current, dirty).catch(() => null);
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
      return {
        example: "從這 4 題挑有感覺的寫起就夠了，每題寫 1–2 句也能幫明年定出清晰方向。",
        clues: Object.values(questionClues).flat().slice(0, 5),
        questions: allQuestions.filter((q) => starterSet.has(q.id)),
      };
    }
    if (activeTab === "all") {
      return {
        example: "精選 6 大維度共 12 題，前 5 組手寫筆記也會自然融入重新生成的 AI 年度報告！",
        clues: Object.values(questionClues).flat().slice(0, 6),
        questions: allQuestions,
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
    return { example: grp?.starter_example ?? "", clues: questionClues[activeTab] ?? [], questions: grp?.questions ?? [] };
  }, [catalog, activeTab, questionClues, localAnswers]);

  const handleTabSwitch = (nextTab: string) => {
    void flushDirtyAnswers();
    setActiveTab(nextTab);
  };

  const handleAnswerChange = (questionId: string, nextVal: string) => {
    const nextMap = { ...localRef.current, [questionId]: nextVal };
    localRef.current = nextMap;
    setLocalAnswers(nextMap);
    if (saveState === "saved") setSaveState("idle");
  };

  const handleSynthesize = async () => {
    await flushDirtyAnswers();
    setSynthesizing(true);
    setSynthError(null);
    try {
      onReviewUpdated(await annualReviewApi.synthesizeReflections(year, selectedPersonaId));
    } catch (err) {
      setSynthError(err instanceof Error ? err.message : "提煉失敗，請確認至少寫完一題。");
    } finally {
      setSynthesizing(false);
    }
  };

  const handleAdoptSuggestion = async (item: ActionSuggestionItem) => {
    const created = await annualReviewApi.createGoal({
      target_year: year + 1,
      title: item.title,
      goal_type: item.goal_type,
      category: item.category,
      why_note: item.why_note,
    });
    onGoalAdopted(created);
  };

  const tabCls = (active: boolean, tone: "primary" | "soft" | "sage" = "soft") => {
    if (!active) return "bg-[var(--wasat-surface-muted)]/60 text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]";
    if (tone === "primary") return "bg-[#D97757] text-white shadow-sm";
    if (tone === "sage") return "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]";
    return "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D]";
  };

  return (
    <WarmInteractiveCard glowTone="amber" padding="md">
      <div className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
              <BookOpen className="w-4 h-4 text-[#D4954A] dark:text-[#E0A95C]" />
              <span>第二層：慢想自省工作坊（12 題精華・完全選填）</span>
            </div>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              全部題目皆為選填，挑 2–4 題有感覺的寫就好；離開輸入框自動儲存，重新生成年報絕不蓋掉你的文字。
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs">
            {saveState === "saving" && <span className="text-[11px] text-[var(--wasat-text-muted)]">儲存中…</span>}
            {saveState === "saved" && (
              <span className="flex items-center gap-1 text-[11px] text-[#4F8A6E] dark:text-[#6EB08F] font-semibold">
                <Check className="w-3 h-3" />
                <span>已儲存</span>
              </span>
            )}
            <span className="px-2.5 py-1 rounded-full bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] font-bold text-[11px]">
              已寫 {answeredCount} / {catalog?.total_questions ?? 12} 題
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <button type="button" onClick={() => handleTabSwitch("starter")} className={`px-3 py-1.5 rounded-xl font-bold transition ${tabCls(activeTab === "starter", "primary")}`}>
            🌟 精選 4 題入門
          </button>
          <button type="button" onClick={() => handleTabSwitch("all")} className={`px-3 py-1.5 rounded-xl font-bold transition ${tabCls(activeTab === "all")}`}>
            全部 12 題
          </button>
          {(catalog?.groups ?? []).map((g) => (
            <button key={g.group_id} type="button" onClick={() => handleTabSwitch(g.group_id)} className={`px-2.5 py-1.5 rounded-xl font-bold transition ${tabCls(activeTab === g.group_id)}`}>
              {shortGroupLabel(g.title)}
            </button>
          ))}
          <button type="button" onClick={() => handleTabSwitch("answered")} className={`px-3 py-1.5 rounded-xl font-bold transition ${tabCls(activeTab === "answered", "sage")}`}>
            已寫 ({answeredCount})
          </button>
        </div>

        <AnnualWorkshopList
          example={visibleItems.example}
          clues={visibleItems.clues}
          questions={visibleItems.questions}
          localAnswers={localAnswers}
          showClues={showClues}
          onToggleClues={() => setShowClues((p) => !p)}
          onAnswerChange={handleAnswerChange}
          onAnswerBlur={(qid) => void flushDirtyAnswers(qid)}
        />

        <div className="pt-2 border-t border-dashed border-[var(--wasat-border)] space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs text-[var(--wasat-text-muted)]">
              寫完幾題後，可請夥伴幫你抓出反覆出現的線索與可一鍵採納的下一步：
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
          {synthError && <div className="text-xs font-semibold text-rose-600 dark:text-rose-400">{synthError}</div>}
          <AnnualSynthesisCard
            synthesisMd={reflectionSynthesisMd}
            actionSuggestions={actionSuggestions}
            onAdoptSuggestion={handleAdoptSuggestion}
          />
        </div>
      </div>
    </WarmInteractiveCard>
  );
};
