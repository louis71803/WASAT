import React, { useState, useEffect, useCallback } from "react";
import {
  reportsApi,
  type MonthlyReportResponse,
  type MonthlyReportListItem,
} from "@/api/reports";
import { ReportMetricsCards } from "@/components/reports/ReportMetricsCards";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { Calendar, RefreshCw, Sparkles, FileText, Send } from "lucide-react";

export const MonthlyReportView: React.FC = () => {
  const [, setReportsList] = useState<MonthlyReportListItem[]>([]);
  const [selectedMonth, setSelectedMonth] = useState<string>(() => {
    const d = new Date();
    // Default to previous month if day <= 7, otherwise current month
    const prevM = new Date(d.getFullYear(), d.getMonth() - 1, 1);
    return `${prevM.getFullYear()}-${String(prevM.getMonth() + 1).padStart(2, "0")}`;
  });
  const [currentReport, setCurrentReport] = useState<MonthlyReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadReportsList = useCallback(async () => {
    try {
      const list = await reportsApi.listMonthly();
      setReportsList(list);
    } catch {
      // Graceful fallback
    }
  }, []);

  const loadReport = useCallback(async (month: string) => {
    setLoading(true);
    setFeedback(null);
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
    loadReportsList();
    loadReport(selectedMonth);
  }, [loadReportsList, loadReport, selectedMonth]);

  const handleGenerate = async (push = false) => {
    setGenerating(true);
    setFeedback(null);
    try {
      const res = await reportsApi.generateMonthly(selectedMonth, push);
      setCurrentReport(res);
      await loadReportsList();
      setFeedback(push ? "已成功重新產生報表並推播摘要至 Discord / 終端通知！" : "報表計算完成！");
    } catch (err) {
      setFeedback(`產生報表失敗：${err instanceof Error ? err.message : String(err)}`);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Top Filter and Actions */}
      <WarmInteractiveCard glowTone="terracotta" padding="md">
        <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span className="font-bold text-[var(--wasat-text)]">選擇報表月份：</span>
            <input
              type="month"
              value={selectedMonth}
              onChange={(e) => setSelectedMonth(e.target.value)}
              className="px-2.5 py-1.5 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[var(--wasat-surface-muted)] font-mono text-xs focus:outline-none"
            />
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => handleGenerate(false)}
              disabled={generating}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[var(--wasat-border)] hover:bg-[var(--wasat-surface-muted)] font-bold transition disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${generating ? "animate-spin" : ""}`} />
              <span>{currentReport ? "重新計算報表" : "立即產生報表"}</span>
            </button>

            <button
              type="button"
              onClick={() => handleGenerate(true)}
              disabled={generating}
              className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold shadow-sm transition disabled:opacity-50"
            >
              <Send className="w-3.5 h-3.5" />
              <span>產生並推播摘要</span>
            </button>
          </div>
        </div>
      </WarmInteractiveCard>

      {feedback && (
        <div className="p-3 rounded-xl bg-[var(--wasat-accent-soft)] border border-[#D97757]/25 text-[#C46344] dark:text-[#E88D6D] text-xs font-semibold">
          {feedback}
        </div>
      )}

      {loading ? (
        <div className="p-12 text-center text-xs text-[var(--wasat-text-muted)]">載入月度報表資料中...</div>
      ) : !currentReport ? (
        <WarmInteractiveCard glowTone="neutral" padding="md">
          <div className="py-8 text-center space-y-3">
            <FileText className="w-8 h-8 text-[var(--wasat-text-muted)] mx-auto" />
            <p className="text-sm font-bold">尚未產生 {selectedMonth} 的月度總結報表</p>
            <p className="text-xs text-[var(--wasat-text-muted)]">
              點擊上方「立即產生報表」，系統將聚合收支、專注時間、習慣達標率與日記並由助理撰寫總結信。
            </p>
          </div>
        </WarmInteractiveCard>
      ) : (
        <div className="space-y-4">
          <ReportMetricsCards metrics={currentReport.metrics} />

          <WarmInteractiveCard glowTone="amber" padding="md">
            <div className="space-y-3">
              <div className="flex items-center justify-between pb-3 border-b border-dashed border-[var(--wasat-border)]">
                <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
                  <Sparkles className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
                  <span>助理月度生活總結信 (Persona Letter)</span>
                </div>
                <span className="text-[11px] text-[var(--wasat-text-muted)] font-mono">
                  產生時間：{currentReport.generated_at}
                </span>
              </div>

              <div className="prose dark:prose-invert max-w-none text-xs leading-relaxed whitespace-pre-wrap font-sans text-[var(--wasat-text)]">
                {currentReport.summary_md}
              </div>
            </div>
          </WarmInteractiveCard>
        </div>
      )}
    </div>
  );
};
