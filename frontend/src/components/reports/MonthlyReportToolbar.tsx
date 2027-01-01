import React from "react";
import { ArrowRight, Briefcase, Calendar, RefreshCw, Send, Sparkles } from "lucide-react";
import type { MonthlyReportListItem } from "@/api/reports";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmMonthPicker } from "@/components/common/WarmMonthPicker";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

interface MonthlyReportToolbarProps {
  selectedMonth: string;
  selectedYear: number;
  isDecember: boolean;
  reportsList: MonthlyReportListItem[];
  personaOptions: WarmSelectOption[];
  selectedPersonaId: string;
  hasReport: boolean;
  generating: boolean;
  onMonthChange: (ym: string) => void;
  onPersonaChange: (pid: string) => void;
  onOpenInvestments: () => void;
  onGenerate: (push: boolean) => void;
  onOpenAnnualReview?: (year: number) => void;
}

export const MonthlyReportToolbar: React.FC<MonthlyReportToolbarProps> = ({
  selectedMonth,
  selectedYear,
  isDecember,
  reportsList,
  personaOptions,
  selectedPersonaId,
  hasReport,
  generating,
  onMonthChange,
  onPersonaChange,
  onOpenInvestments,
  onGenerate,
  onOpenAnnualReview,
}) => {
  return (
    <div className="space-y-4">
      <WarmInteractiveCard glowTone="terracotta" padding="md">
        <div className="space-y-2.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <Calendar className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
              <WarmMonthPicker
                value={selectedMonth}
                onChange={(ym) => {
                  if (ym) onMonthChange(ym);
                }}
                allowClear={false}
              />
              {personaOptions.length > 0 && (
                <WarmSelect
                  value={selectedPersonaId}
                  options={personaOptions}
                  onChange={onPersonaChange}
                  placeholder="撰寫夥伴"
                  className="w-44"
                />
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={onOpenInvestments}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] font-bold text-[var(--wasat-text)]"
              >
                <Briefcase className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
                <span>投資與匯率</span>
              </button>

              <button
                type="button"
                onClick={() => onGenerate(false)}
                disabled={generating}
                title="重新整理財報與夥伴信（絕不覆蓋手寫修正筆記）"
                className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm transition disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${generating ? "animate-spin" : ""}`} />
                <span>{hasReport ? "重新整理月報" : "生成月報"}</span>
              </button>

              <button
                type="button"
                onClick={() => onGenerate(true)}
                disabled={generating}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] hover:bg-[var(--wasat-surface-muted)] font-bold text-[var(--wasat-text)] transition disabled:opacity-50"
              >
                <Send className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
                <span>推播摘要</span>
              </button>
            </div>
          </div>

          {reportsList.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-dashed border-[var(--wasat-border)]">
              <span className="text-[11px] text-[var(--wasat-text-muted)]">已存月報：</span>
              {reportsList.slice(0, 6).map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => onMonthChange(r.report_month)}
                  className={`px-2 py-0.5 rounded-lg font-mono text-[11px] font-bold transition ${
                    selectedMonth === r.report_month
                      ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D]"
                      : "bg-[var(--wasat-surface-muted)]/60 text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
                  }`}
                >
                  {r.report_month}
                </button>
              ))}
            </div>
          )}
        </div>
      </WarmInteractiveCard>

      {isDecember && (
        <WarmInteractiveCard glowTone="terracotta" padding="md">
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="space-y-1 max-w-2xl">
              <div className="flex items-center gap-2 font-extrabold text-sm text-[#C46344] dark:text-[#E88D6D]">
                <Sparkles className="w-4 h-4" />
                <span>12 月建議直接進行年度回顧</span>
              </div>
              <p className="text-[var(--wasat-text-muted)] leading-relaxed">
                為了避免年底重複撰寫兩份反思，12 月的目標檢視與慢想筆記建議直接集中於年度回顧完成；下方仍保留 12 月純數據與財報線圖供你查閱。
              </p>
            </div>
            {onOpenAnnualReview && (
              <button
                type="button"
                onClick={() => onOpenAnnualReview(selectedYear)}
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm shrink-0"
              >
                <span>前往 {selectedYear} 年度回顧</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </WarmInteractiveCard>
      )}
    </div>
  );
};
