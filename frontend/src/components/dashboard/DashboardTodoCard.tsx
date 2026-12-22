import React from "react";
import { Calendar, CalendarCheck2, CheckCircle2 } from "lucide-react";
import type { ScheduleItemResponse } from "@/api/scheduler";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface Props {
  items: ScheduleItemResponse[];
  onToggleDone: (id: number) => Promise<void>;
}

interface FormattedDue {
  label: string;
  isOverdue: boolean;
  hasDate: boolean;
}

function formatTodoDate(raw: string | null): FormattedDue {
  if (!raw || !raw.trim()) {
    return { label: "無指定日期", isOverdue: false, hasDate: false };
  }
  const text = raw.trim();
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const dateOnlyMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);

  if (dateOnlyMatch) {
    const y = Number(dateOnlyMatch[1]);
    const m = Number(dateOnlyMatch[2]);
    const d = Number(dateOnlyMatch[3]);
    const dt = new Date(y, m - 1, d);
    const label =
      y !== now.getFullYear()
        ? `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`
        : `${String(m).padStart(2, "0")}/${String(d).padStart(2, "0")}`;
    return { label, isOverdue: dt < todayStart, hasDate: true };
  }

  const dt = new Date(text);
  if (Number.isNaN(dt.getTime())) {
    return { label: text.slice(0, 16), isOverdue: false, hasDate: true };
  }

  const y = dt.getFullYear();
  const mm = String(dt.getMonth() + 1).padStart(2, "0");
  const dd = String(dt.getDate()).padStart(2, "0");
  const hh = String(dt.getHours()).padStart(2, "0");
  const mi = String(dt.getMinutes()).padStart(2, "0");
  const hasTime = !(hh === "00" && mi === "00");
  const datePart = y !== now.getFullYear() ? `${y}-${mm}-${dd}` : `${mm}/${dd}`;
  const label = hasTime ? `${datePart} ${hh}:${mi}` : datePart;
  const isOverdue = hasTime ? dt.getTime() < now.getTime() : dt < todayStart;
  return { label, isOverdue, hasDate: true };
}

export const DashboardTodoCard: React.FC<Props> = ({ items, onToggleDone }) => {
  return (
    <WarmInteractiveCard glowTone="sage" padding="md">
      <div className="space-y-2.5">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-extrabold text-[var(--wasat-text)] flex items-center gap-2">
            <CalendarCheck2 className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>待辦日程清單</span>
          </h2>
          {items.length > 0 && (
            <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-[#4F8A6E]/10 text-[#4F8A6E] dark:bg-[#6EB08F]/15 dark:text-[#6EB08F]">
              {items.length} 項
            </span>
          )}
        </div>

        {items.length === 0 ? (
          <p className="text-xs text-[var(--wasat-text-muted)] py-6 text-center">
            今天目前沒有待處理的排程。
          </p>
        ) : (
          <div className="space-y-2 max-h-[245px] 2xl:max-h-[290px] overflow-y-auto pr-1">
            {items.map((item) => {
              const due = formatTodoDate(item.start_at ?? item.remind_at);
              return (
                <div
                  key={item.id}
                  className="p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)] transition-colors hover:border-[#4F8A6E]/45 space-y-1.5"
                >
                  <div className="flex items-start gap-2 min-w-0">
                    <button
                      type="button"
                      onClick={() => void onToggleDone(item.id)}
                      className="mt-0.5 text-[var(--wasat-text-muted)] hover:text-[#4F8A6E] dark:hover:text-[#6EB08F] transition-colors shrink-0"
                      title="標記為已完成"
                      aria-label={`標記「${item.title}」為已完成`}
                    >
                      <CheckCircle2 className="w-4 h-4" />
                    </button>
                    <span className="text-xs font-semibold leading-snug text-[var(--wasat-text)] line-clamp-2 min-w-0 flex-1">
                      {item.title}
                    </span>
                  </div>

                  <div className="pl-6 flex items-center justify-between gap-2 flex-wrap">
                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-mono font-semibold shrink-0 whitespace-nowrap border ${
                        due.isOverdue
                          ? "bg-[#D97757]/15 text-[#C46344] dark:bg-[#E88D6D]/20 dark:text-[#E88D6D] border-[#D97757]/30"
                          : due.hasDate
                          ? "bg-[var(--wasat-surface)] text-[var(--wasat-text-muted)] border-[var(--wasat-border)]"
                          : "bg-transparent text-[var(--wasat-text-muted)]/75 border-transparent px-0"
                      }`}
                    >
                      <Calendar className="w-3 h-3 shrink-0" />
                      <span>{due.isOverdue ? `逾期 · ${due.label}` : due.label}</span>
                    </span>

                    <span className="text-[10px] px-2 py-0.5 rounded-md bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] font-bold shrink-0 whitespace-nowrap">
                      {item.category}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </WarmInteractiveCard>
  );
};
