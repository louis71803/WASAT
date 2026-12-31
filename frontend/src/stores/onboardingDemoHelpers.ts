import type { ConversationDetailResponse, MessageItem } from "@/api/agent";
import type { HabitResponse, HeatmapDayCell, HeatmapResponse } from "@/api/habits";
import type {
  PomodoroStatusResponse,
  TimelineEventItem,
  TimelineResponse,
} from "@/api/scheduler";
import type { ActivePomodoroState } from "@/hooks/useActivePomodoro";

export const DEMO_HABIT_ID = -9101;
export const DEMO_TIMELINE_EVENT_ID = -9201;

export function getLocalTodayYMD(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(
    now.getDate()
  ).padStart(2, "0")}`;
}

export function buildDemoHabit(checked: boolean): HabitResponse {
  const nowIso = new Date().toISOString();
  return {
    id: DEMO_HABIT_ID,
    name: "每天運動 30 分鐘",
    icon: "💪",
    color: "#4F8A6E",
    unit: "次",
    target_per_day: 1,
    frequency_type: "daily",
    target_per_week: null,
    week_count: checked ? 1 : 0,
    end_date: null,
    archived: false,
    created_at: nowIso,
    today_count: checked ? 1 : 0,
    today_log_ids: checked ? [DEMO_HABIT_ID] : [],
    current_streak: checked ? 1 : 0,
    longest_streak: checked ? 1 : 0,
  };
}

export function toActivePomodoroState(
  pomo: PomodoroStatusResponse | null
): ActivePomodoroState | null {
  if (!pomo) return null;
  const active = pomo.status === "running" || pomo.status === "paused";
  const safeTotal = Math.max(1, Math.floor(pomo.duration_sec));
  const safeRem = Math.max(0, Math.floor(pomo.remaining_sec));
  const ratio = active ? Math.max(0, Math.min(1, safeRem / safeTotal)) : 0;
  return {
    active,
    status: pomo.status,
    taskTitle: pomo.task_title,
    remainingSec: active ? safeRem : 0,
    totalSec: active ? safeTotal : 0,
    ratio,
  };
}

export function mergeDemoConversation(
  realConv: ConversationDetailResponse | null,
  demoMessages: MessageItem[]
): ConversationDetailResponse | null {
  if (demoMessages.length === 0) return realConv;
  const nowIso = new Date().toISOString();
  if (!realConv) {
    return {
      id: -9000,
      title: "✨ 互動示範沙盒（零寫入）",
      channel: "web",
      is_archived: false,
      created_at: nowIso,
      updated_at: nowIso,
      messages: demoMessages,
    };
  }
  return { ...realConv, messages: [...realConv.messages, ...demoMessages] };
}

export function mergeDemoHabits(
  realHabits: HabitResponse[],
  demoHabit: HabitResponse | null
): HabitResponse[] {
  if (!demoHabit) return realHabits;
  return [demoHabit, ...realHabits.filter((h) => h.id !== demoHabit.id)];
}

function buildEmptyHeatmapBaseline(days = 365): HeatmapDayCell[] {
  const cells: HeatmapDayCell[] = [];
  const today = new Date();
  for (let i = days - 1; i >= 0; i -= 1) {
    const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - i);
    const ymd = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
      d.getDate()
    ).padStart(2, "0")}`;
    cells.push({ date: ymd, count: 0, level: 0, details: [] });
  }
  return cells;
}

export function mergeDemoHeatmap(
  realHeatmap: HeatmapResponse | null,
  demoHabit: HabitResponse | null,
  demoDate: string | null
): HeatmapResponse | null {
  if (!demoHabit || !demoDate) return realHeatmap;
  const baseCells =
    realHeatmap && realHeatmap.cells.length > 0 ? realHeatmap.cells : buildEmptyHeatmapBaseline(365);
  let bumpedActiveDay = false;
  const nextCells: HeatmapDayCell[] = baseCells.map((cell) => {
    if (cell.date !== demoDate) return cell;
    if (cell.count === 0) bumpedActiveDay = true;
    return {
      ...cell,
      count: cell.count + 1,
      level: 4,
      details: [
        {
          habit_id: demoHabit.id,
          habit_name: demoHabit.name,
          icon: demoHabit.icon,
          color: demoHabit.color,
          count: 1,
          unit: demoHabit.unit,
        },
        ...cell.details,
      ],
    };
  });
  return {
    days: realHeatmap?.days ?? 365,
    start_date: realHeatmap?.start_date ?? nextCells[0]?.date ?? demoDate,
    end_date: realHeatmap?.end_date ?? demoDate,
    habit_id: realHeatmap?.habit_id ?? null,
    total_logs: (realHeatmap?.total_logs ?? 0) + 1,
    active_days: (realHeatmap?.active_days ?? 0) + (bumpedActiveDay ? 1 : 0),
    max_streak: Math.max(1, realHeatmap?.max_streak ?? 0),
    cells: nextCells,
  };
}

export function mergeDemoTimeline(
  realTimeline: TimelineResponse | null,
  demoEvent: TimelineEventItem | null,
  bonusMin: number,
  view: "day" | "week" | "month",
  targetDate: string
): TimelineResponse | null {
  if (!demoEvent && bonusMin <= 0) return realTimeline;
  const base: TimelineResponse = realTimeline ?? {
    view,
    target_date: targetDate,
    start_date: targetDate,
    end_date: targetDate,
    total_events: 0,
    completed_events: 0,
    total_focus_minutes: 0,
    category_stats: [],
    events: [],
  };
  const nextEvents = demoEvent ? [demoEvent, ...base.events] : base.events;
  const statsMap = new Map(base.category_stats.map((s) => [s.category, { ...s }]));
  if (bonusMin > 0 && demoEvent) {
    const existing = statsMap.get(demoEvent.category);
    if (existing) {
      existing.total_minutes += bonusMin;
      existing.count += 1;
      existing.top_titles = [demoEvent.title, ...(existing.top_titles ?? [])].slice(0, 3);
    } else {
      statsMap.set(demoEvent.category, {
        category: demoEvent.category,
        total_minutes: bonusMin,
        count: 1,
        pct: 100,
        top_titles: [demoEvent.title],
      });
    }
  }
  const statList = Array.from(statsMap.values());
  const totalMin = statList.reduce((acc, s) => acc + s.total_minutes, 0) || 1;
  return {
    ...base,
    total_events: base.total_events + (demoEvent ? 1 : 0),
    completed_events: base.completed_events + (demoEvent ? 1 : 0),
    total_focus_minutes: base.total_focus_minutes + bonusMin,
    category_stats: statList.map((s) => ({ ...s, pct: Math.round((s.total_minutes / totalMin) * 100) })),
    events: nextEvents,
  };
}
