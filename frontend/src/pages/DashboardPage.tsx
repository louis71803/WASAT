import React, { useState, useEffect, useCallback } from "react";
import { RefreshCw, Cpu } from "lucide-react";
import {
  financeApi,
  type FinanceSummaryResponse,
  type FinanceOptionsResponse,
  type RecentTransactionItem,
} from "@/api/finance";
import { schedulerApi, type ScheduleItemResponse } from "@/api/scheduler";
import { settingsApi } from "@/api/settings";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { FinanceOverviewCard } from "@/components/dashboard/FinanceOverviewCard";
import { DashboardTodoCard } from "@/components/dashboard/DashboardTodoCard";
import { QuickExpenseForm } from "@/components/finance/QuickExpenseForm";
import { RecentTransactionsCard } from "@/components/finance/RecentTransactionsCard";
import { VirtualCubicFrame } from "@/components/virtual-cubic/VirtualCubicFrame";

export const DashboardPage: React.FC = () => {
  const [currency, setCurrency] = useState("TWD");
  const [summary, setSummary] = useState<FinanceSummaryResponse | null>(null);
  const [options, setOptions] = useState<FinanceOptionsResponse | null>(null);
  const [recentTxs, setRecentTxs] = useState<RecentTransactionItem[]>([]);
  const [todayTasks, setTodayTasks] = useState<ScheduleItemResponse[]>([]);
  const [fireflyBaseUrl, setFireflyBaseUrl] = useState("http://localhost:18080");
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async (curr: string) => {
    setLoading(true);
    try {
      const [sumRes, optRes, recentRes, schedRes, settingsRes] = await Promise.all([
        financeApi.getSummary("month", curr).catch(() => null),
        financeApi.getOptions().catch(() => null),
        financeApi.getRecentTransactions(10).catch(() => []),
        schedulerApi.listItems(undefined, "pending").catch(() => []),
        settingsApi.getSettings().catch(() => null),
      ]);
      if (sumRes) setSummary(sumRes);
      if (optRes) setOptions(optRes);
      setRecentTxs(recentRes || []);
      setTodayTasks(
        (schedRes || []).filter((item) => item.kind === "todo" || item.kind === "reminder")
      );
      if (settingsRes?.firefly_base_url) {
        setFireflyBaseUrl(settingsRes.firefly_base_url.replace(/\/+$/, ""));
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData(currency);
  }, [currency, loadData]);

  const handleToggleTask = async (id: number) => {
    await schedulerApi.updateItem(id, { status: "done" });
    setTodayTasks((prev) => prev.filter((t) => t.id !== id));
  };

  const optionCodes = options?.currencies.map((c) => c.code) ?? [];
  const summaryCodes = summary?.available_currencies ?? [];
  const mergedCurrencies = Array.from(new Set([...optionCodes, ...summaryCodes]));
  const currencies = mergedCurrencies.length > 0 ? mergedCurrencies : ["TWD", "EUR", "USD"];

  return (
    <div className="max-w-[1440px] mx-auto">
      {/* Clean Borderless Header on Canvas */}
      <header className="flex items-end justify-between gap-4 px-1 mb-3.5">
        <div>
          <h1 className="text-xl md:text-2xl font-bold tracking-tight text-[var(--wasat-text)]">
            今日總覽儀表板
          </h1>
          <p className="text-xs text-[var(--wasat-text-muted)] mt-0.5">
            檢視收支、預算餘額、近期交易與待辦排程
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadData(currency)}
          disabled={loading}
          title="重新整理儀表板資料"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md border border-dashed border-[#DFD4C4] dark:border-[#3A342E] text-[var(--wasat-text)] hover:border-[#D97757]/55 hover:text-[#D97757] dark:hover:text-[#E88D6D] shadow-sm transition-all disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          <span>刷新</span>
        </button>
      </header>

      {/* 12-Column Responsive Bento Grid (Balanced 8/4 split) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* Left Primary Viewport */}
        <div className="lg:col-span-8 flex flex-col gap-4">
          <FinanceOverviewCard
            currency={currency}
            currencies={currencies}
            summary={summary}
            fireflyBaseUrl={fireflyBaseUrl}
            onCurrencyChange={setCurrency}
          />

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-stretch">
            <QuickExpenseForm
              currency={currency}
              options={options}
              onCurrencyChange={setCurrency}
              onRecorded={() => loadData(currency)}
            />
            <RecentTransactionsCard
              items={recentTxs}
              options={options}
              onDeleted={() => loadData(currency)}
            />
          </div>
        </div>

        {/* Right Ambient Info Column */}
        <div className="lg:col-span-4 flex flex-col gap-4">
          <WarmInteractiveCard glowTone="neutral" padding="sm">
            <div className="flex flex-col items-center">
              <h2 className="text-sm font-extrabold text-[var(--wasat-text)] mb-2.5 self-start flex items-center gap-2">
                <Cpu className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
                <span>HoloCubic 終端</span>
              </h2>
              <VirtualCubicFrame />
              <p className="text-[11px] text-[var(--wasat-text-muted)] text-center mt-2.5 leading-relaxed">
                共用 <code className="font-mono text-[#D97757] dark:text-[#E88D6D]">/ws/cubic</code> 即時終端協議
              </p>
            </div>
          </WarmInteractiveCard>

          <DashboardTodoCard
            items={todayTasks}
            onToggleDone={handleToggleTask}
            onChanged={() => loadData(currency)}
          />
        </div>
      </div>
    </div>
  );
};
