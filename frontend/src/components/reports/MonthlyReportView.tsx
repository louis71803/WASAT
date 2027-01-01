import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ChevronDown, ChevronUp, FileText, Mail, Sparkles } from "lucide-react";
import { agentApi, type PersonaResponse } from "@/api/agent";
import {
  reportsApi,
  type MonthlyReportListItem,
  type MonthlyReportResponse,
} from "@/api/reports";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import type { WarmSelectOption } from "@/components/common/WarmSelect";
import { InvestmentAccountsModal } from "@/components/reports/InvestmentAccountsModal";
import { MonthlyAuditSection } from "@/components/reports/MonthlyAuditSection";
import { MonthlyLegacyFinanceCard } from "@/components/reports/MonthlyLegacyFinanceCard";
import { MonthlyReflectionForm } from "@/components/reports/MonthlyReflectionForm";
import { MonthlyReportToolbar } from "@/components/reports/MonthlyReportToolbar";
import { ReportMetricsCards } from "@/components/reports/ReportMetricsCards";
import { ReviewFinanceCharts } from "@/components/reports/ReviewFinanceCharts";

interface MonthlyReportViewProps {
  onOpenAnnualReview?: (year: number) => void;
}

function getDefaultPrevMonth(): string {
  const d = new Date();
  const prev = new Date(d.getFullYear(), d.getMonth() - 1, 1);
  return `${prev.getFullYear()}-${String(prev.getMonth() + 1).padStart(2, "0")}`;
}

export const MonthlyReportView: React.FC<MonthlyReportViewProps> = ({
  onOpenAnnualReview,
}) => {
  const [reportsList, setReportsList] = useState<MonthlyReportListItem[]>([]);
  const [personas, setPersonas] = useState<PersonaResponse[]>([]);
  const [selectedPersonaId, setSelectedPersonaId] = useState<string>("");
  const [selectedMonth, setSelectedMonth] = useState<string>(getDefaultPrevMonth);
  const [currentReport, setCurrentReport] = useState<MonthlyReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [investModalOpen, setInvestModalOpen] = useState(false);
  const [expandDecReflection, setExpandDecReflection] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([
      reportsApi
        .listMonthly()
        .then((list) => {
          setReportsList(list);
          if (list.length > 0) setSelectedMonth(list[0].report_month);
        })
        .catch(() => null),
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

  const loadReport = useCallback(async (month: string) => {
    setLoading(true);
    setFeedback(null);
    setExpandDecReflection(false);
    try {
      const rep = await reportsApi.getMonthly(month);
      setCurrentReport(rep);
    } catch {
      setCurrentReport(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadReport(selectedMonth);
  }, [selectedMonth, loadReport]);

  const personaOptions: WarmSelectOption[] = useMemo(
    () =>
      personas.map((p) => ({
        value: String(p.id),
        label: p.is_active ? `${p.name}（目前啟用）` : p.name,
      })),
    [personas]
  );

  const handleGenerate = async (push = false) => {
    setGenerating(true);
    setFeedback(null);
    try {
      const pid = selectedPersonaId ? Number(selectedPersonaId) : null;
      const res = await reportsApi.generateMonthly(selectedMonth, push, pid, true);
      setCurrentReport(res);
      void reportsApi.listMonthly().then(setReportsList).catch(() => null);
      setFeedback(
        push
          ? "已重新產生月度回顧並推播摘要至通知中心 / Discord（已保留手寫修正筆記）！"
          : "月度回顧計算完成（已完整保留你的手寫修正筆記）！"
      );
    } catch (err) {
      setFeedback(`產生月報失敗：${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setGenerating(false);
    }
  };

  const selectedYear = Number(selectedMonth.slice(0, 4)) || new Date().getFullYear();
  const isDecember =
    selectedMonth.endsWith("-12") || Boolean(currentReport?.is_december_annual_recommended);
  const consolidated = currentReport?.metrics.consolidated_finance ?? null;

  return (
    <div className="space-y-4">
      <MonthlyReportToolbar
        selectedMonth={selectedMonth}
        selectedYear={selectedYear}
        isDecember={isDecember}
        reportsList={reportsList}
        personaOptions={personaOptions}
        selectedPersonaId={selectedPersonaId}
        hasReport={Boolean(currentReport)}
        generating={generating}
        onMonthChange={setSelectedMonth}
        onPersonaChange={setSelectedPersonaId}
        onOpenInvestments={() => setInvestModalOpen(true)}
        onGenerate={(push) => void handleGenerate(push)}
        onOpenAnnualReview={onOpenAnnualReview}
      />

      {feedback && (
        <div className="p-3 rounded-xl bg-[var(--wasat-accent-soft)] border border-[#D97757]/25 text-[#C46344] dark:text-[#E88D6D] text-xs font-semibold">
          {feedback}
        </div>
      )}

      {loading ? (
        <div className="p-12 text-center text-xs text-[var(--wasat-text-muted)]">載入月度回顧資料中…</div>
      ) : !currentReport ? (
        <WarmInteractiveCard glowTone="amber" padding="md">
          <div className="py-8 text-center space-y-3 max-w-lg mx-auto">
            <FileText className="w-8 h-8 text-[#D97757] dark:text-[#E88D6D] mx-auto" />
            <p className="text-sm font-extrabold text-[var(--wasat-text)]">
              尚未產生 {selectedMonth} 的月度回顧
            </p>
            <p className="text-xs leading-relaxed text-[var(--wasat-text-muted)]">
              一鍵彙整該月 Firefly III 近 6 個月收支／淨資產線圖、專注時數、習慣達標率與下月硬期限，並由夥伴撰寫專屬總結信。
            </p>
            <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
              <button
                type="button"
                onClick={() => void handleGenerate(false)}
                disabled={generating}
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold shadow-sm disabled:opacity-50"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>立即生成 {selectedMonth} 月度回顧</span>
              </button>
              {isDecember && onOpenAnnualReview && (
                <button
                  type="button"
                  onClick={() => onOpenAnnualReview(selectedYear)}
                  className="px-4 py-2 rounded-xl border border-[var(--wasat-border)] text-xs font-bold text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)]"
                >
                  直接前往 {selectedYear} 年度回顧
                </button>
              )}
            </div>
          </div>
        </WarmInteractiveCard>
      ) : (
        <div className="space-y-4">
          <ReportMetricsCards metrics={currentReport.metrics} />

          {consolidated ? (
            <ReviewFinanceCharts
              title={`${selectedMonth} 整合財報與近 6 個月趨勢`}
              fireflyAvailable={currentReport.metrics.firefly_available}
              consolidated={consolidated}
              trendSeries={consolidated.trend_series ?? []}
              currencyStats={currentReport.metrics.financial_stats}
              topCategoriesBase={consolidated.top_categories_base ?? []}
              investments={consolidated.investments ?? []}
              onOpenInvestments={() => setInvestModalOpen(true)}
            />
          ) : (
            <MonthlyLegacyFinanceCard
              month={selectedMonth}
              stats={currentReport.metrics.financial_stats}
              upgrading={generating}
              onUpgrade={() => void handleGenerate(false)}
            />
          )}

          <MonthlyAuditSection
            month={selectedMonth}
            systemAudit={currentReport.metrics.system_audit ?? null}
          />

          {isDecember && !expandDecReflection ? (
            <button
              type="button"
              onClick={() => setExpandDecReflection(true)}
              className="w-full flex items-center justify-between px-4 py-3 rounded-2xl border border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/40 text-xs font-bold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] transition"
            >
              <span>12 月反思建議寫於年度回顧（仍要檢視或補寫 12 月修正筆記請點此展開）</span>
              <ChevronDown className="w-4 h-4" />
            </button>
          ) : (
            <div className="space-y-2">
              {isDecember && (
                <button
                  type="button"
                  onClick={() => setExpandDecReflection(false)}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                >
                  <ChevronUp className="w-3.5 h-3.5" />
                  <span>收合 12 月修正筆記</span>
                </button>
              )}
              <MonthlyReflectionForm
                month={selectedMonth}
                initial={currentReport.reflection}
                onSaved={(updated) => setCurrentReport(updated)}
              />
            </div>
          )}

          <WarmInteractiveCard glowTone="amber" padding="md">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-dashed border-[var(--wasat-border)]">
                <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
                  <Mail className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
                  <span>夥伴月度生活總結信</span>
                  {currentReport.persona_name && (
                    <span className="px-2 py-0.5 rounded-full bg-[var(--wasat-accent-soft)] text-[11px] font-bold text-[#C46344] dark:text-[#E88D6D]">
                      {currentReport.persona_name}
                    </span>
                  )}
                </div>
                <span className="text-[11px] text-[var(--wasat-text-muted)] font-mono">
                  產生時間：{currentReport.generated_at}
                </span>
              </div>

              <SimpleMarkdown
                content={currentReport.summary_md}
                className="space-y-2 text-[13px] leading-relaxed text-[var(--wasat-text)]"
              />
            </div>
          </WarmInteractiveCard>
        </div>
      )}

      <InvestmentAccountsModal
        open={investModalOpen}
        defaultMonth={selectedMonth}
        onClose={() => setInvestModalOpen(false)}
        onUpdated={() => {
          if (currentReport) void handleGenerate(false);
        }}
      />
    </div>
  );
};
