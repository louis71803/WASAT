import React, { useState } from "react";
import { CalendarRange } from "lucide-react";
import {
  schedulerApi,
  type ScheduleItemResponse,
  type TimelineEventItem,
} from "@/api/scheduler";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { TodoEditModal } from "@/components/dashboard/TodoEditModal";
import { ScheduleEventModal } from "@/components/scheduler/ScheduleEventModal";
import { formatScheduleCategory } from "@/utils/scheduleCategories";

interface Props {
  events: TimelineEventItem[];
  loading: boolean;
  onRefresh: () => Promise<void>;
}

function formatEventMeta(ev: TimelineEventItem): string {
  const timePart = ev.start_at && ev.start_at.length >= 16 ? ev.start_at.slice(11, 16) : "";
  if (ev.source_type === "todo") {
    return timePart && timePart !== "00:00" ? `${timePart} · 待辦` : "待辦";
  }
  if (ev.source_type === "reminder") {
    return timePart && timePart !== "00:00" ? `${timePart} · 提醒` : "提醒";
  }
  if (ev.source_type === "pomodoro") {
    return `${timePart || "專注"} · ${ev.duration_min} 分鐘`;
  }
  if (ev.is_all_day || ev.duration_min === 0) {
    return "全天";
  }
  return `${timePart || "全天"} · ${ev.duration_min} 分鐘`;
}

export const TimelineEventList: React.FC<Props> = ({ events, loading, onRefresh }) => {
  const [editingSchedule, setEditingSchedule] = useState<ScheduleItemResponse | null>(null);
  const [editingTodo, setEditingTodo] = useState<ScheduleItemResponse | null>(null);
  const [openingId, setOpeningId] = useState<number | null>(null);

  const handleOpenEvent = async (ev: TimelineEventItem) => {
    if (ev.source_type === "pomodoro" || openingId !== null) return;
    setOpeningId(ev.id);
    try {
      const full = await schedulerApi.getItem(ev.id);
      if (full.kind === "schedule") {
        setEditingSchedule(full);
      } else {
        setEditingTodo(full);
      }
    } catch {
      // Ignore if item was already deleted
    } finally {
      setOpeningId(null);
    }
  };

  return (
    <>
      <WarmInteractiveCard glowTone="amber" padding="md" contentClassName="space-y-3">
        <h2 className="text-sm font-extrabold flex items-center gap-2">
          <CalendarRange className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
          <span>日程事件時間軸</span>
        </h2>

        {loading ? (
          <div className="text-xs text-[var(--wasat-text-muted)] py-6 text-center">載入中...</div>
        ) : events.length === 0 ? (
          <div className="text-xs text-[var(--wasat-text-muted)] py-6 text-center">
            該時段尚無任何排程或專注事件。
          </div>
        ) : (
          <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
            {events.map((ev) => {
              const editable = ev.source_type !== "pomodoro";
              return (
                <div
                  key={`${ev.source_type}-${ev.id}`}
                  role={editable ? "button" : undefined}
                  tabIndex={editable ? 0 : undefined}
                  title={editable ? "點擊編輯或刪除此行程" : "專注番茄鐘紀錄"}
                  aria-label={editable ? `編輯或刪除行程「${ev.title}」` : undefined}
                  onClick={() => {
                    if (editable) void handleOpenEvent(ev);
                  }}
                  onKeyDown={(e) => {
                    if (editable && (e.key === "Enter" || e.key === " ")) {
                      e.preventDefault();
                      void handleOpenEvent(ev);
                    }
                  }}
                  className={`p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)] flex items-center justify-between text-xs transition-colors ${
                    editable
                      ? "cursor-pointer hover:border-[#D97757]/50 hover:bg-[#D97757]/[0.04] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30"
                      : ""
                  } ${openingId === ev.id ? "opacity-65" : ""}`}
                >
                  <div className="flex flex-col truncate pr-2">
                    <span className="font-semibold truncate text-[var(--wasat-text)]">{ev.title}</span>
                    <span className="text-[11px] text-[var(--wasat-text-muted)] font-mono">
                      {formatEventMeta(ev)}
                    </span>
                  </div>
                  <span className="text-[10px] px-2 py-0.5 rounded-md font-bold bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] shrink-0">
                    {formatScheduleCategory(ev.category)}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </WarmInteractiveCard>

      <ScheduleEventModal
        item={editingSchedule}
        onClose={() => setEditingSchedule(null)}
        onSaved={onRefresh}
      />

      <TodoEditModal
        item={editingTodo}
        onClose={() => setEditingTodo(null)}
        onSaved={onRefresh}
      />
    </>
  );
};
