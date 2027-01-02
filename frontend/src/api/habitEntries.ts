import { request } from "./client";
import type { HabitResponse } from "./habits";

export type EntrySource = "web" | "chat" | "discord";

export interface HabitEntryCreate {
  amount?: number | null;
  progress_to?: number | null;
  log_date?: string | null;
  summary?: string;
  content_md?: string;
  metrics?: Record<string, string | number | boolean>;
  tags?: string[];
  source?: EntrySource;
}

export interface HabitEntryUpdate {
  amount?: number;
  log_date?: string | null;
  summary?: string;
  content_md?: string;
  metrics?: Record<string, string | number | boolean>;
  tags?: string[];
}

export interface HabitEntryResponse {
  id: number;
  habit_id: number;
  habit_log_id: number | null;
  log_date: string;
  amount: number;
  summary: string;
  content_md: string;
  metrics: Record<string, unknown>;
  tags: string[];
  source: string;
  created_at: string;
  updated_at: string;
}

export interface HabitEntryCreateResponse {
  entry: HabitEntryResponse;
  habit: HabitResponse;
  amount_logged: number;
}

export interface WeeklyTrendPoint {
  week_label: string;
  week_start: string;
  total_amount: number;
  entry_count: number;
  active_days: number;
}

export interface MetricSeriesPoint {
  date: string;
  value: number;
  summary: string;
}

export interface MetricSeries {
  key: string;
  latest_value: number;
  max_value: number;
  min_value: number;
  points: MetricSeriesPoint[];
}

export interface HabitGrowthStatsResponse {
  habit_id: number;
  habit_name: string;
  unit: string;
  total_amount: number;
  total_progress: number;
  total_target: number | null;
  progress_pct: number | null;
  total_entries: number;
  active_days: number;
  current_streak: number;
  longest_streak: number;
  weekly_trend: WeeklyTrendPoint[];
  metric_series: MetricSeries[];
}

export const habitEntriesApi = {
  create: (habitId: number, payload: HabitEntryCreate) =>
    request<HabitEntryCreateResponse>(`/api/v1/habits/${habitId}/entries`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  list: (
    habitId: number,
    opts?: { keyword?: string; days?: number; limit?: number }
  ) => {
    const params = new URLSearchParams();
    if (opts?.keyword?.trim()) params.set("keyword", opts.keyword.trim());
    if (opts?.days) params.set("days", String(opts.days));
    if (opts?.limit) params.set("limit", String(opts.limit));
    const qs = params.toString();
    return request<HabitEntryResponse[]>(
      `/api/v1/habits/${habitId}/entries${qs ? `?${qs}` : ""}`
    );
  },

  update: (entryId: number, payload: HabitEntryUpdate) =>
    request<HabitEntryResponse>(`/api/v1/habits/entries/${entryId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  remove: (entryId: number) =>
    request<void>(`/api/v1/habits/entries/${entryId}`, {
      method: "DELETE",
    }),

  getStats: (habitId: number, weeks = 8) =>
    request<HabitGrowthStatsResponse>(
      `/api/v1/habits/${habitId}/stats?weeks=${weeks}`
    ),

  archiveCompleted: (habitId: number) =>
    request<HabitResponse>(`/api/v1/habits/${habitId}/archive`, {
      method: "POST",
    }),
};
