import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Sparkles } from "lucide-react";
import { agentApi, type PersonaResponse } from "@/api/agent";
import {
  annualReviewApi,
  type AnnualQuestionsCatalogResponse,
  type AnnualReviewListItem,
  type AnnualReviewResponse,
  type ReviewGoalResponse,
} from "@/api/annualReview";
import { ApiError } from "@/api/client";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import type { WarmSelectOption } from "@/components/common/WarmSelect";
import { AnnualGoalsSection } from "@/components/reports/AnnualGoalsSection";
import { AnnualQuestionsWorkshop } from "@/components/reports/AnnualQuestionsWorkshop";
import { AnnualReportSummary } from "@/components/reports/AnnualReportSummary";
import { AnnualReviewToolbar } from "@/components/reports/AnnualReviewToolbar";
import { InvestmentAccountsModal } from "@/components/reports/InvestmentAccountsModal";

function getSmartDefaultYear(): number {
  const now = new Date();
  return now.getMonth() === 0 ? now.getFullYear() - 1 : now.getFullYear();
}

function upsertGoalList(list: ReviewGoalResponse[], goal: ReviewGoalResponse): ReviewGoalResponse[] {
  const exists = list.some((g) => g.id === goal.id);
  return exists ? list.map((g) => (g.id === goal.id ? goal : g)) : [...list, goal];
}

interface AnnualReviewViewProps {
  initialYear?: number | null;
  onOpenGoalsDashboard?: () => void;
}

export const AnnualReviewView: React.FC<AnnualReviewViewProps> = ({
  initialYear = null,
  onOpenGoalsDashboard,
}) => {
  const [selectedYear, setSelectedYear] = useState<number>(
    () => initialYear ?? getSmartDefaultYear()
  );
  const [reviewsList, setReviewsList] = useState<AnnualReviewListItem[]>([]);
  const [catalog, setCatalog] = useState<AnnualQuestionsCatalogResponse | null>(null);
  const [personas, setPersonas] = useState<PersonaResponse[]>([]);
  const [selectedPersonaId, setSelectedPersonaId] = useState<string>("");
  const [review, setReview] = useState<AnnualReviewResponse | null>(null);
  const [standaloneGoalsCur, setStandaloneGoalsCur] = useState<ReviewGoalResponse[]>([]);
  const [standaloneGoalsNext, setStandaloneGoalsNext] = useState<ReviewGoalResponse[]>([]);
  const [showCustomRange, setShowCustomRange] = useState(false);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [investModalOpen, setInvestModalOpen] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      annualReviewApi.listReviews().then(setReviewsList).catch(() => null),
      agentApi
        .getPersonas()
        .then((list) => {
          setPersonas(list);
          const active = list.find((p) => p.is_active) ?? list[0];
          if (active) setSelectedPersonaId(String(active.id));
        })
        .catch(() => null),
    ]);
  }, []);

  useEffect(() => {
    void annualReviewApi.getQuestions(selectedYear).then(setCatalog).catch(() => null);
  }, [selectedYear]);

  const loadYearData = useCallback(async (year: number) => {
    setLoading(true);
    setFeedback(null);
    try {
      const rep = await annualReviewApi.getReview(year);
      setReview(rep);
      setStandaloneGoalsCur(rep.goals_current_year);
      setStandaloneGoalsNext(rep.goals_next_year);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setReview(null);
        const [gCur, gNext] = await Promise.all([
          annualReviewApi.listGoals(year).catch(() => []),
          annualReviewApi.listGoals(year + 1).catch(() => []),
        ]);
        setStandaloneGoalsCur(gCur);
        setStandaloneGoalsNext(gNext);
      } else {
        setFeedback(err instanceof Error ? err.message : "讀取年度回顧失敗");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (typeof initialYear === "number") {
      setSelectedYear(initialYear);
    }
  }, [initialYear]);

  useEffect(() => {
    void loadYearData(selectedYear);
  }, [selectedYear, loadYearData]);

  // In-place goal mutations prevent full-page reload / scroll jumping out of Layer 3.
  const handleGoalUpserted = useCallback(
    (goal: ReviewGoalResponse) => {
      if (goal.target_year === selectedYear) {
        setStandaloneGoalsCur((prev) => upsertGoalList(prev, goal));
      } else if (goal.target_year === selectedYear + 1) {
        setStandaloneGoalsNext((prev) => upsertGoalList(prev, goal));
      }
      setReview((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          goals_current_year:
            goal.target_year === prev.review_year
              ? upsertGoalList(prev.goals_current_year, goal)
              : prev.goals_current_year,
          goals_next_year:
            goal.target_year === prev.review_year + 1
              ? upsertGoalList(prev.goals_next_year, goal)
              : prev.goals_next_year,
        };
      });
    },
    [selectedYear]
  );

  const handleGoalRemoved = useCallback((goalId: number) => {
    setStandaloneGoalsCur((prev) => prev.filter((g) => g.id !== goalId));
    setStandaloneGoalsNext((prev) => prev.filter((g) => g.id !== goalId));
    setReview((prev) =>
      prev
        ? {
            ...prev,
            goals_current_year: prev.goals_current_year.filter((g) => g.id !== goalId),
            goals_next_year: prev.goals_next_year.filter((g) => g.id !== goalId),
          }
        : prev
    );
  }, []);

  const yearOptions: WarmSelectOption[] = useMemo(() => {
    const nowY = new Date().getFullYear();
    const years = new Set<number>([nowY, nowY - 1, nowY - 2, selectedYear]);
    for (const item of reviewsList) years.add(item.review_year);
    return Array.from(years)
      .sort((a, b) => b - a)
      .map((y) => ({ value: String(y), label: `${y} 年度` }));
  }, [reviewsList, selectedYear]);

  const personaOptions: WarmSelectOption[] = useMemo(
    () =>
      personas.map((p) => ({
        value: String(p.id),
        label: p.is_active ? `${p.name}（目前啟用）` : p.name,
      })),
    [personas]
  );

  const handleGenerate = async () => {
    setGenerating(true);
    setFeedback(null);
    try {
      const res = await annualReviewApi.generateReview(selectedYear, {
        start_date: showCustomRange && startDate ? startDate : null,
        end_date: showCustomRange && endDate ? endDate : null,
        persona_id: selectedPersonaId ? Number(selectedPersonaId) : null,
        bypass_cache: true,
      });
      setReview(res);
      setStandaloneGoalsCur(res.goals_current_year);
      setStandaloneGoalsNext(res.goals_next_year);
      void annualReviewApi.listReviews().then(setReviewsList).catch(() => null);
      setFeedback(`已完成 ${selectedYear} 年度回顧更新（已完整保留你的手寫 12 題作答）！`);
    } catch (err) {
      setFeedback(`生成失敗：${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setGenerating(false);
    }
  };

  const handleExport = async () => {
    setExporting(true);
    try {
      const res = await annualReviewApi.exportMarkdown(selectedYear);
      setFeedback(`已匯出 ${res.filename}`);
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "匯出失敗，請先生成年度報告或寫下作答。");
    } finally {
      setExporting(false);
    }
  };

  const scrollToSection = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const parsedPersonaId = selectedPersonaId ? Number(selectedPersonaId) : null;

  return (
    <div className="space-y-4">
      <AnnualReviewToolbar
        selectedYear={selectedYear}
        yearOptions={yearOptions}
        selectedPersonaId={selectedPersonaId}
        personaOptions={personaOptions}
        hasReview={Boolean(review)}
        showCustomRange={showCustomRange}
        startDate={startDate}
        endDate={endDate}
        generating={generating}
        exporting={exporting}
        onYearChange={setSelectedYear}
        onPersonaChange={setSelectedPersonaId}
        onToggleCustomRange={() => setShowCustomRange((p) => !p)}
        onStartDateChange={setStartDate}
        onEndDateChange={setEndDate}
        onOpenInvestments={() => setInvestModalOpen(true)}
        onGenerate={() => void handleGenerate()}
        onExport={() => void handleExport()}
        onJumpSection={scrollToSection}
      />

      {feedback && (
        <div className="p-3 rounded-xl bg-[var(--wasat-accent-soft)] border border-[#D97757]/25 text-[#C46344] dark:text-[#E88D6D] text-xs font-semibold">
          {feedback}
        </div>
      )}

      <section id="annual-layer-1">
        {loading ? (
          <div className="p-10 text-center text-xs text-[var(--wasat-text-muted)]">
            載入 {selectedYear} 年度回顧中…
          </div>
        ) : review ? (
          <AnnualReportSummary review={review} onOpenInvestments={() => setInvestModalOpen(true)} />
        ) : (
          <WarmInteractiveCard glowTone="amber" padding="md">
            <div className="py-8 text-center space-y-3 max-w-lg mx-auto">
              <Sparkles className="w-8 h-8 text-[#D97757] dark:text-[#E88D6D] mx-auto" />
              <p className="text-sm font-extrabold text-[var(--wasat-text)]">
                開始製作 {selectedYear} 年度回顧
              </p>
              <p className="text-xs leading-relaxed text-[var(--wasat-text-muted)]">
                點擊上方「生成年度報告」，系統將自動從 Firefly III 拉取 12 個月歷史收支與淨資產曲線、彙整專注時數、習慣與壓縮記憶並撰寫夥伴長信；下方的慢想 12 題與跨年目標完全選填，隨時都能開始。
              </p>
            </div>
          </WarmInteractiveCard>
        )}
      </section>

      <section id="annual-layer-2">
        <AnnualQuestionsWorkshop
          year={selectedYear}
          catalog={catalog}
          answers={review?.answers ?? {}}
          questionClues={review?.question_clues ?? {}}
          reflectionSynthesisMd={review?.reflection_synthesis_md ?? ""}
          actionSuggestions={review?.action_suggestions ?? []}
          selectedPersonaId={parsedPersonaId}
          onReviewUpdated={(updated) => setReview(updated)}
          onGoalAdopted={handleGoalUpserted}
        />
      </section>

      <section id="annual-layer-3">
        <AnnualGoalsSection
          reviewYear={selectedYear}
          goalsCurrentYear={review?.goals_current_year ?? standaloneGoalsCur}
          goalsNextYear={review?.goals_next_year ?? standaloneGoalsNext}
          suggestedNextGoals={review?.ai_summary?.suggested_next_goals ?? []}
          selectedPersonaId={parsedPersonaId}
          onGoalUpserted={handleGoalUpserted}
          onGoalRemoved={handleGoalRemoved}
          onOpenGoalsDashboard={onOpenGoalsDashboard}
        />
      </section>

      <InvestmentAccountsModal
        open={investModalOpen}
        defaultMonth={`${selectedYear}-12`}
        onClose={() => setInvestModalOpen(false)}
        onUpdated={() => {
          if (review) void handleGenerate();
        }}
      />
    </div>
  );
};
