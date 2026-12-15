import React, { useState, useEffect, useCallback } from "react";
import {
  financeApi,
  type FinanceSummaryResponse,
  type FinanceOptionsResponse,
  type RecentTransactionItem,
} from "@/api/finance";
import { schedulerApi, type ScheduleItemResponse } from "@/api/scheduler";
import { settingsApi } from "@/api/settings";
import { VirtualCubicFrame } from "@/components/virtual-cubic/VirtualCubicFrame";
import { CategoryDonutCard } from "@/components/charts/CategoryDonutCard";
import { QuickExpenseForm } from "@/components/finance/QuickExpenseForm";
import { RecentTransactionsCard } from "@/components/finance/RecentTransactionsCard";
import {
  Wallet,
  TrendingDown,
  CalendarCheck2,
  RefreshCw,
  CheckCircle2,
  ExternalLink,
} from "lucide-react";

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
        (schedRes || []).filter((item) => item.kind === "todo" || item.kind === "reminder"),
      );
      if (settingsRes?.firefly_base_url) {
        setFireflyBaseUrl(settingsRes.firefly_base_url.replace(/\/+$/, ""));
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData(currency);
  }, [currency, loadData]);

  const handleToggleTask = async (id: number) => {
    await schedulerApi.updateItem(id, { status: "done" });
    setTodayTasks((prev) => prev.filter((t) => t.id !== id));
  };

  const currencies = summary?.available_currencies?.length
    ? summary.available_currencies
    : options?.currencies.map((c) => c.code) || ["TWD", "EUR", "USD"];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <div>
          <h1 className="text-xl font-extrabold text-slate-900 dark:text-slate-100 tracking-tight">
            今日總覽儀表板
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            即時檢視各幣別收支（嚴格隔離不混加）、預算餘額、近期交易與待辦排程
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1 text-[11px] font-semibold">
            <a
              href={`${fireflyBaseUrl}/accounts/asset`}
              target="_blank"
              rel="noreferrer"
              className="px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-1 text-slate-600 dark:text-slate-300"
            >
              <span>Firefly 帳戶</span>
              <ExternalLink className="w-3 h-3" />
            </a>
            <a
              href={`${fireflyBaseUrl}/budgets`}
              target="_blank"
              rel="noreferrer"
              className="px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-1 text-slate-600 dark:text-slate-300"
            >
              <span>預算設定</span>
              <ExternalLink className="w-3 h-3" />
            </a>
          </div>

          <div className="flex items-center gap-1.5 bg-slate-100 dark:bg-slate-800 p-1 rounded-xl">
            {currencies.map((c) => (
              <button
                key={c}
                onClick={() => setCurrency(c)}
                className={`px-3 py-1 rounded-lg text-xs font-bold font-mono transition-all ${
                  currency === c
                    ? "bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm"
                    : "text-slate-500 hover:text-slate-900 dark:hover:text-slate-200"
                }`}
              >
                {c}
              </button>
            ))}
          </div>
          <button
            onClick={() => loadData(currency)}
            disabled={loading}
            className="p-2 rounded-xl text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            title="重新整理"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
              <div className="flex items-center justify-between text-xs text-slate-500 font-medium">
                <span>本日支出 ({currency})</span>
                <TrendingDown className="w-4 h-4 text-amber-500" />
              </div>
              <div className="text-2xl font-extrabold font-mono text-slate-900 dark:text-slate-100 mt-2">
                {summary?.today_spent.toLocaleString() || "0"}
              </div>
              <div className="text-[11px] text-slate-400 mt-1">單一幣別統計</div>
            </div>

            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
              <div className="flex items-center justify-between text-xs text-slate-500 font-medium">
                <span>本月總開銷 ({currency})</span>
                <Wallet className="w-4 h-4 text-indigo-500" />
              </div>
              <div className="text-2xl font-extrabold font-mono text-slate-900 dark:text-slate-100 mt-2">
                {summary?.month_spent.toLocaleString() || "0"}
              </div>
              <div className="text-[11px] text-slate-400 mt-1">
                預算 {summary?.month_budget.toLocaleString() || "0"}
              </div>
            </div>

            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
              <div className="flex items-center justify-between text-xs text-slate-500 font-medium">
                <span>預算剩餘額度</span>
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
              </div>
              <div className="text-2xl font-extrabold font-mono text-emerald-600 dark:text-emerald-400 mt-2">
                {summary?.month_remaining.toLocaleString() || "0"}
              </div>
              <div className="text-[11px] text-slate-400 mt-1">防超支預警</div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <QuickExpenseForm
              currency={currency}
              options={options}
              onCurrencyChange={setCurrency}
              onRecorded={() => loadData(currency)}
            />
            <CategoryDonutCard
              currency={currency}
              categories={summary?.top_categories || []}
            />
          </div>

          <RecentTransactionsCard
            items={recentTxs}
            onDeleted={() => loadData(currency)}
          />

          <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100 mb-3 flex items-center gap-2">
              <CalendarCheck2 className="w-4 h-4 text-sky-500" />
              待辦日程清單
            </h2>
            {todayTasks.length === 0 ? (
              <p className="text-xs text-slate-400 py-3 text-center">今天目前沒有待處理的排程。</p>
            ) : (
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                {todayTasks.map((t) => (
                  <div
                    key={t.id}
                    className="flex items-center justify-between p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60"
                  >
                    <div className="flex items-center gap-2.5 truncate">
                      <button
                        onClick={() => handleToggleTask(t.id)}
                        className="text-slate-400 hover:text-emerald-500"
                        title="標記為已完成"
                      >
                        <CheckCircle2 className="w-4 h-4" />
                      </button>
                      <span className="text-xs font-semibold truncate">{t.title}</span>
                    </div>
                    <span className="text-[10px] px-2 py-0.5 rounded bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-400 font-bold">
                      {t.category}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm flex flex-col items-center h-fit">
          <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100 mb-4 self-start">
            實體設備模擬器 (HoloCubic)
          </h2>
          <VirtualCubicFrame />
          <p className="text-[11px] text-slate-400 text-center mt-4 leading-relaxed">
            與物理硬體完全共用 <code className="font-mono text-indigo-500">/ws/cubic</code> 反向 WebSocket 協議。
          </p>
        </div>
      </div>
    </div>
  );
};
