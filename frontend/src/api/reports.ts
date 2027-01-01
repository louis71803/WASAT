import { request } from "./client";
import type { ConsolidatedFinanceOverview } from "./investments";
import type { GoalMissReason, GoalStatus, ReviewGoalResponse } from "./annualReview";

export interface ReportCurrencyStat {
  currency: string;
  total_spent: number;
  total_income: number;
  net_savings: number;
  top_categories: Array<{ name: string; amount: number; pct: number }>;
  change_vs_last_month_pct?: number | null;
  is_low_base_comparison?: boolean;
  change_vs_last_month_note?: string | null;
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
  actual_count: intOrNum;
  target_count: intOrNum;
  completion_pct: number;
}

type intOrNum = number;

export interface MonthlyGoalCheckinItem {
  goal_id: number;
  status?: GoalStatus;
  miss_reason?: GoalMissReason | null;
  reflection_note?: string;
}

export interface MonthlyReflectionPayload {
  milestones: string[];
  goal_checkins: MonthlyGoalCheckinItem[];
  stop_habit: string;
  strengthen_habit: string;
  free_note: string;
}

export interface MonthlyAttachmentsSummary {
  total_count?: number;
  pinned_count?: number;
  unpinned_count?: number;
  by_category?: Record<string, number>;
}

export interface MonthlySystemAudit {
  month: string;
  next_month: string;
  today_iso: string;
  exercise: {
    habits: Array<{
      habit_id: number;
      name: string;
      icon: string;
      actual_count: number;
      target_count: number;
      completion_pct: number;
    }>;
    average_completion_pct: number | null;
    completed_health_schedules: number;
  };
  pending_admin_todos: Array<{
    id: number;
    kind: string;
    title: string;
    category: string;
    due_at: string;
  }>;
  next_month_deadlines: Array<{
    id: number;
    kind: string;
    title: string;
    category: string;
    at: string;
    status: string;
  }>;
  annual_goals: ReviewGoalResponse[];
  habit_highlights: {
    strongest: ReportHabitStat | null;
    needs_attention: ReportHabitStat | null;
  };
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
    top_tags?: Array<{ tag: string; count: number }>;
    highlights?: Array<{ date: string; title: string; mood: string; snippet: string }>;
  } | null;
  attachments?: MonthlyAttachmentsSummary | null;
  consolidated_finance?: ConsolidatedFinanceOverview | null;
  system_audit?: MonthlySystemAudit | null;
}

export interface MonthlyReportResponse {
  id: number;
  report_month: string;
  metrics: MonthlyReportMetrics;
  summary_md: string;
  generated_at: string;
  pushed_at?: string | null;
  persona_id?: number | null;
  persona_name?: string | null;
  reflection?: MonthlyReflectionPayload | null;
  is_december_annual_recommended?: boolean;
}

export interface MonthlyReportListItem {
  id: number;
  report_month: string;
  generated_at: string;
  pushed_at?: string | null;
  overall_habit_pct: number;
  firefly_available: boolean;
  persona_id?: number | null;
  has_reflection?: boolean;
}

export const reportsApi = {
  listMonthly: () => request<MonthlyReportListItem[]>("/api/v1/reports/monthly"),

  getMonthly: (month: string) =>
    request<MonthlyReportResponse>(`/api/v1/reports/monthly/${month}`),

  generateMonthly: (
    month: string,
    push = false,
    personaId?: number | null,
    bypassCache = false
  ) => {
    const params = new URLSearchParams({
      push: push ? "true" : "false",
      bypass_cache: bypassCache ? "true" : "false",
    });
    if (typeof personaId === "number") {
      params.set("persona_id", String(personaId));
    }
    return request<MonthlyReportResponse>(
      `/api/v1/reports/monthly/${month}/generate?${params.toString()}`,
      { method: "POST" }
    );
  },

  saveReflection: (month: string, payload: MonthlyReflectionPayload) =>
    request<MonthlyReportResponse>(`/api/v1/reports/monthly/${month}/reflection`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
};
