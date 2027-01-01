import React from "react";
import { Briefcase, CalendarRange, Download, RefreshCw, Sparkles } from "lucide-react";
import { WarmDatePicker } from "@/components/common/WarmDatePicker";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

interface AnnualReviewToolbarProps {
  selectedYear: number;
  yearOptions: WarmSelectOption[];
  selectedPersonaId: string;
  personaOptions: WarmSelectOption[];
  hasReview: boolean;
  showCustomRange: boolean;
  startDate: string;
  endDate: string;
  generating: boolean;
  exporting: boolean;
  onYearChange: (year: number) => void;
  onPersonaChange: (pid: string) => void;
  onToggleCustomRange: () => void;
  onStartDateChange: (val: string) => void;
  onEndDateChange: (val: string) => void;
  onOpenInvestments: () => void;
  onGenerate: () => void;
  onExport: () => void;
  onJumpSection: (id: string) => void;
}

export const AnnualReviewToolbar: React.FC<AnnualReviewToolbarProps> = ({
  selectedYear,
  yearOptions,
  selectedPersonaId,
  personaOptions,
  hasReview,
  showCustomRange,
  startDate,
  endDate,
  generating,
  exporting,
  onYearChange,
  onPersonaChange,
  onToggleCustomRange,
  onStartDateChange,
  onEndDateChange,
  onOpenInvestments,
  onGenerate,
  onExport,
  onJumpSection,
}) => {
  return (
    <WarmInteractiveCard glowTone="terracotta" padding="md">
      <div className="space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <WarmSelect
              value={String(selectedYear)}
              options={yearOptions}
              onChange={(v) => onYearChange(Number(v))}
              className="w-32"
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
            <button
              type="button"
              onClick={onToggleCustomRange}
              className={`flex items-center gap-1 px-2.5 py-1.5 rounded-xl border font-semibold transition ${
                showCustomRange
                  ? "border-[#D97757]/50 bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]"
                  : "border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              <CalendarRange className="w-3.5 h-3.5" />
              <span>自訂起訖日</span>
            </button>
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
              onClick={onGenerate}
              disabled={generating}
              title="重新整理 AI 年報與財報曲線（絕不覆蓋手寫 30 題作答）"
              className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
            >
              {hasReview ? (
                <RefreshCw className={`w-3.5 h-3.5 ${generating ? "animate-spin" : ""}`} />
              ) : (
                <Sparkles className="w-3.5 h-3.5" />
              )}
              <span>{generating ? "彙整中…" : hasReview ? "重新整理年報" : "生成年度報告"}</span>
            </button>
            <button
              type="button"
              onClick={onExport}
              disabled={!hasReview || exporting}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] hover:bg-[var(--wasat-surface-muted)] font-bold disabled:opacity-40"
            >
              <Download className="w-3.5 h-3.5" />
              <span>匯出 .md</span>
            </button>
          </div>
        </div>

        {showCustomRange && (
          <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-dashed border-[var(--wasat-border)]">
            <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
              自訂統計區間（留空預設全年）：
            </span>
            <WarmDatePicker value={startDate} onChange={onStartDateChange} placeholder={`${selectedYear}-01-01`} />
            <span className="text-[var(--wasat-text-muted)]">～</span>
            <WarmDatePicker value={endDate} onChange={onEndDateChange} placeholder={`${selectedYear}-12-31`} />
          </div>
        )}

        <div className="flex flex-wrap items-center gap-1.5 pt-1">
          {(
            [
              ["annual-layer-1", "① AI 年報與財報"],
              ["annual-layer-2", "② 慢想 30 題（選填）"],
              ["annual-layer-3", "③ 跨年目標閉環"],
            ] as const
          ).map(([anchor, label]) => (
            <button
              key={anchor}
              type="button"
              onClick={() => onJumpSection(anchor)}
              className="px-2.5 py-1 rounded-lg bg-[var(--wasat-surface-muted)]/70 hover:bg-[var(--wasat-accent-soft)] text-[11px] font-bold text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] transition"
            >
              {label}
            </button>
          ))}
        </div>
      </div>
    </WarmInteractiveCard>
  );
};
