import { request } from "./client";

export type LogSchemaHint = "general" | "reading" | "workout" | "study" | "custom";

export interface HabitResponse {
  id: number;
  name: string;
  icon: string;
  color: string;
  unit: string;
  target_per_day: number;
  frequency_type?: string;
  target_per_week?: number | null;
  week_count?: number;
  streak_unit?: string;
  end_date?: string | null;
  archived: boolean;
  created_at: string;
  log_schema_hint?: LogSchemaHint;
  total_target?: number | null;
  initial_progress?: number;
  completed_at?: string | null;
  today_count: number;
  today_amount?: number;
  today_checked_in?: boolean;
  today_goal_met?: boolean;
  today_log_ids: number[];
  current_streak: number;
  longest_streak: number;
  total_progress?: number;
  progress_pct?: number | null;
  suggested_today?: number | null;
  suggested_tomorrow?: number | null;
  estimated_finish_date?: string | null;
  is_total_completed?: boolean;
}

export interface HabitCreate {
  name: string;
  icon?: string;
  color?: string;
  unit?: string;
  target_per_day?: number;
  frequency_type?: string;
  target_per_week?: number | null;
  end_date?: string | null;
  log_schema_hint?: LogSchemaHint;
  total_target?: number | null;
  initial_progress?: number;
}

export interface HabitUpdate {
  name?: string;
  icon?: string;
  color?: string;
  unit?: string;
  target_per_day?: number;
  frequency_type?: string;
  target_per_week?: number | null;
  end_date?: string | null;
  archived?: boolean;
  log_schema_hint?: LogSchemaHint;
  total_target?: number | null;
  initial_progress?: number;
}

export interface HabitLogCreate {
  count?: number;
  log_date?: string | null;
  note?: string;
}

export interface HabitLogResponse {
  id: number;
  habit_id: number;
  habit_name: string;
  log_date: string;
  count: number;
  note: string;
  created_at: string;
  today_total: number;
  target_per_day: number;
  current_streak: number;
  longest_streak: number;
}

export interface HeatmapDetailItem {
  habit_id: number;
  habit_name: string;
  icon: string;
  color: string;
  count: number;
  unit: string;
}

export interface HeatmapDayCell {
  date: string;
  count: number;
  level: 0 | 1 | 2 | 3 | 4;
  details: HeatmapDetailItem[];
}

export interface HeatmapResponse {
  days: number;
  start_date: string;
  end_date: string;
  habit_id: number | null;
  total_logs: number;
  active_days: number;
  max_streak: number;
  cells: HeatmapDayCell[];
}

export const habitsApi = {
  list: (includeArchived = false) =>
    request<HabitResponse[]>(
      `/api/v1/habits?include_archived=${includeArchived ? "true" : "false"}`
    ),

  create: (payload: HabitCreate) =>
    request<HabitResponse>("/api/v1/habits", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  update: (habitId: number, payload: HabitUpdate) =>
    request<HabitResponse>(`/api/v1/habits/${habitId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  remove: (habitId: number) =>
    request<void>(`/api/v1/habits/${habitId}`, {
      method: "DELETE",
    }),

  logCheckin: (habitId: number, payload: HabitLogCreate = {}) =>
    request<HabitLogResponse>(`/api/v1/habits/${habitId}/log`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  undoLog: (logId: number) =>
    request<void>(`/api/v1/habits/logs/${logId}`, {
      method: "DELETE",
    }),

  getHeatmap: (days = 365, habitId?: number | null) => {
    const params = new URLSearchParams({ days: String(days) });
    if (habitId !== undefined && habitId !== null) {
      params.append("habit_id", String(habitId));
    }
    return request<HeatmapResponse>(`/api/v1/habits/heatmap?${params.toString()}`);
  },
};
