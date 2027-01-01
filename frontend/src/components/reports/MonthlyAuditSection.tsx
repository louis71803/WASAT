import React, { useEffect, useState } from "react";
import {
  Activity,
  CalendarClock,
  Check,
  CheckCircle2,
  Circle,
  ClipboardCheck,
} from "lucide-react";
import type { MonthlySystemAudit } from "@/api/reports";
import { schedulerApi } from "@/api/scheduler";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { MonthlyGoalsCheckinCard } from "@/components/reports/MonthlyGoalsCheckinCard";

interface MonthlyAuditSectionProps {
  month: string;
  systemAudit: MonthlySystemAudit | null;
}

export const MonthlyAuditSection: React.FC<MonthlyAuditSectionProps> = ({
  month,
  systemAudit,
}) => {
  const year = Number(month.slice(0, 4)) || new Date().getFullYear();
  const [doneTodoIds, setDoneTodoIds] = useState<Set<number>>(new Set());
  const [busyTodoId, setBusyTodoId] = useState<number | null>(null);

  useEffect(() => {
    setDoneTodoIds(new Set());
  }, [month]);

  const handleCompleteAdminTodo = async (todoId: number) => {
    setBusyTodoId(todoId);
    try {
      await schedulerApi.updateItem(todoId, { status: "done" });
      setDoneTodoIds((prev) => new Set(prev).add(todoId));
    } finally {
      setBusyTodoId(null);
    }
  };

  const pendingTodos = (systemAudit?.pending_admin_todos ?? []).filter(
    (t) => !doneTodoIds.has(t.id)
  );
  const deadlines = systemAudit?.next_month_deadlines ?? [];
  const ex = systemAudit?.exercise;

  return (
    <div className="space-y-4">
      <MonthlyGoalsCheckinCard
        year={year}
        month={month}
        fallbackGoals={systemAudit?.annual_goals}
      />

      {systemAudit && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <WarmInteractiveCard glowTone="amber" padding="md">
            <div className="space-y-3 text-xs">
              <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
                <ClipboardCheck className="w-4 h-4 text-[#D4954A] dark:text-[#E0A95C]" />
                <span>② 盤點：運動與行政雜務清點</span>
              </div>

              <div className="p-3 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 space-y-1.5">
                <div className="flex items-center justify-between font-bold text-[var(--wasat-text)]">
                  <span className="flex items-center gap-1.5">
                    <Activity className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
                    <span>本月運動與健康達標</span>
                  </span>
                  <span className="font-mono text-[#4F8A6E] dark:text-[#6EB08F]">
                    {ex?.average_completion_pct !== null && ex?.average_completion_pct !== undefined
                      ? `${ex.average_completion_pct}%`
                      : `${ex?.completed_health_schedules ?? 0} 次行程`}
                  </span>
                </div>
                {ex && ex.habits.length > 0 ? (
                  <div className="space-y-1">
                    {ex.habits.map((h) => (
                      <div key={h.habit_id} className="flex justify-between text-[11px] text-[var(--wasat-text-muted)]">
                        <span>{h.icon} {h.name}</span>
                        <span className="font-mono">{h.actual_count}/{h.target_count} ({h.completion_pct}%)</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-[11px] text-[var(--wasat-text-muted)]">
                    本月完成健康相關行程 {ex?.completed_health_schedules ?? 0} 次。
                  </p>
                )}
              </div>

              <div className="space-y-2">
                <div className="font-bold text-[var(--wasat-text-muted)]">
                  待清行政與生活待辦（{pendingTodos.length}）
                </div>
                {pendingTodos.length === 0 ? (
                  <div className="flex items-center gap-1.5 p-3 rounded-xl bg-[#4F8A6E]/12 text-[#4F8A6E] dark:text-[#6EB08F] font-bold">
                    <CheckCircle2 className="w-4 h-4" />
                    <span>本月行政雜務已全數清空</span>
                  </div>
                ) : (
                  <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                    {pendingTodos.map((t) => (
                      <div
                        key={t.id}
                        className="flex items-center justify-between gap-2 p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]"
                      >
                        <button
                          type="button"
                          disabled={busyTodoId === t.id}
                          onClick={() => void handleCompleteAdminTodo(t.id)}
                          className="flex items-center gap-2 min-w-0 text-left group disabled:opacity-50"
                        >
                          <Circle className="w-4 h-4 text-[var(--wasat-text-muted)] group-hover:text-[#4F8A6E] shrink-0" />
                          <span className="font-semibold text-[var(--wasat-text)] truncate">{t.title}</span>
                        </button>
                        <span className="px-2 py-0.5 rounded-md bg-[var(--wasat-surface-muted)] text-[10px] text-[var(--wasat-text-muted)] shrink-0">
                          {t.category}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </WarmInteractiveCard>

          <WarmInteractiveCard glowTone="neutral" padding="md">
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-extrabold text-sm text-[var(--wasat-text)]">
                  <CalendarClock className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
                  <span>③ 期許：{systemAudit.next_month} 關鍵硬期限</span>
                </div>
                <span className="text-[11px] font-mono text-[var(--wasat-text-muted)]">
                  共 {deadlines.length} 項
                </span>
              </div>

              {deadlines.length === 0 ? (
                <div className="p-6 rounded-2xl border border-dashed border-[var(--wasat-border)] text-center text-[var(--wasat-text-muted)]">
                  {systemAudit.next_month} 目前尚無已排定的硬期限或提醒。
                </div>
              ) : (
                <div className="space-y-1.5 max-h-64 overflow-y-auto pr-1">
                  {deadlines.map((d) => (
                    <div
                      key={d.id}
                      className="flex items-center justify-between gap-2 p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/30"
                    >
                      <div className="min-w-0">
                        <div className="font-bold text-[var(--wasat-text)] truncate">{d.title}</div>
                        <div className="text-[10px] font-mono text-[var(--wasat-text-muted)]">
                          {d.at ? d.at.slice(0, 16).replace("T", " ") : "未指定時間"}
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <span className="px-2 py-0.5 rounded-md bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[10px] text-[var(--wasat-text-muted)]">
                          {d.category}
                        </span>
                        {d.status === "done" && (
                          <Check className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </WarmInteractiveCard>
        </div>
      )}
    </div>
  );
};
