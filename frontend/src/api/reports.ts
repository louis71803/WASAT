import { request } from "./client";

export interface ReportCurrencyStat {
  currency: string;
  total_spent: number;
  total_income: number;
  net_savings: number;
  top_categories: Array<{ name: string; amount: number; pct: number }>;
  change_vs_last_month_pct?: number | null;
}

export interface ReportFocusStat {
  total_sessions: number;
  total_minutes: number;
  completed_schedules_count: number;
  completed_todos_count: number;
  top_focus_tasks: Array<{ title: string; minutes: number }>;
}

export interface ReportHabitStat {
  habit_id: number;
  name: string;
  icon: string;
  frequency_type: string;
  target_description: string;
  actual_count: number;
  target_count: number;
  completion_pct: number;
}

export interface MonthlyReportMetrics {
  month: string;
  firefly_available: boolean;
  financial_stats: ReportCurrencyStat[];
  focus_stats: ReportFocusStat;
  habits_stats: ReportHabitStat[];
  overall_habit_pct: number;
  diary_summary?: {
    total_entries: number;
    mood_counts: Record<string, number>;
    top_tags: Array<{ tag: string; count: number }>;
    highlights: Array<{ date: string; title: string; mood: string; snippet: string }>;
  } | null;
}

export interface MonthlyReportResponse {
  id: number;
  report_month: string;
  metrics: MonthlyReportMetrics;
  summary_md: string;
  generated_at: string;
  pushed_at?: string | null;
}

export interface MonthlyReportListItem {
  id: number;
  report_month: string;
  generated_at: string;
  pushed_at?: string | null;
  overall_habit_pct: number;
  firefly_available: boolean;
}

export const reportsApi = {
  listMonthly: () => request<MonthlyReportListItem[]>("/api/v1/reports/monthly"),

  getMonthly: (month: string) =>
    request<MonthlyReportResponse>(`/api/v1/reports/monthly/${month}`),

  generateMonthly: (month: string, push = false) =>
    request<MonthlyReportResponse>(
      `/api/v1/reports/monthly/${month}/generate?push=${push ? "true" : "false"}`,
      { method: "POST" }
    ),
};
