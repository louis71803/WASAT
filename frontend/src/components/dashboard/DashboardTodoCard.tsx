import React from "react";
import { CalendarCheck2, CheckCircle2 } from "lucide-react";
import type { ScheduleItemResponse } from "@/api/scheduler";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface Props {
  items: ScheduleItemResponse[];
  onToggleDone: (id: number) => Promise<void>;
}

export const DashboardTodoCard: React.FC<Props> = ({ items, onToggleDone }) => {
  return (
    <WarmInteractiveCard glowTone="sage" padding="md">
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-extrabold text-[var(--wasat-text)] flex items-center gap-2">
            <CalendarCheck2 className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>待辦日程清單</span>
          </h2>
          {items.length > 0 && (
            <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] border border-[var(--wasat-border)]">
              {items.length} 項
            </span>
          )}
        </div>

        {items.length === 0 ? (
          <p className="text-xs text-[var(--wasat-text-muted)] py-6 text-center">
            今天目前沒有待處理的排程。
          </p>
        ) : (
          <div className="space-y-2 max-h-[220px] overflow-y-auto pr-1">
            {items.map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)] transition-colors hover:border-[#4F8A6E]/45"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <button
                    type="button"
                    onClick={() => void onToggleDone(item.id)}
                    className="text-[var(--wasat-text-muted)] hover:text-[#4F8A6E] dark:hover:text-[#6EB08F] transition-colors shrink-0"
                    title="標記為已完成"
                    aria-label={`標記「${item.title}」為已完成`}
                  >
                    <CheckCircle2 className="w-4 h-4" />
                  </button>
                  <span className="text-xs font-semibold text-[var(--wasat-text)] truncate">
                    {item.title}
                  </span>
                </div>
                <span className="text-[10px] px-2 py-0.5 rounded-md bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] font-bold shrink-0">
                  {item.category}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </WarmInteractiveCard>
  );
};
