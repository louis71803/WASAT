import { request } from "./client";
import type {
  ConsolidatedFinanceOverview,
  InvestmentAccountValuation,
  MonthlyTrendPoint,
} from "./investments";

export type GoalType = "annual_goal" | "monthly_experiment" | "keep_practice";
export type GoalStatus = "active" | "completed" | "adjusted" | "dropped";
export type GoalMissReason = "optimistic" | "priority" | "external" | "adjusted";

export interface AnnualQuestionItem {
  id: string;
  group_id: string;
  title: string;
  hint: string;
  is_starter: boolean;
}

export interface AnnualQuestionGroup {
  group_id: string;
  title: string;
  subtitle: string;
  starter_example: string;
  questions: AnnualQuestionItem[];
}

export interface AnnualQuestionsCatalogResponse {
  total_questions: number;
  starter_question_ids: string[];
  groups: AnnualQuestionGroup[];
}

export interface AnnualReviewGenerateRequest {
  start_date?: string | null;
  end_date?: string | null;
  persona_id?: number | null;
  bypass_cache?: boolean;
}

export interface AnnualAnswerEntry {
  question_id: string;
  answer_md: string;
}

export interface ReviewGoalCreate {
  target_year: number;
  title: string;
  category?: string;
  goal_type?: GoalType;
  why_note?: string;
  check_in_date?: string | null;
  status?: GoalStatus;
  miss_reason?: GoalMissReason | null;
  reflection_note?: string;
}

export interface ReviewGoalUpdate {
  title?: string;
  category?: string;
  goal_type?: GoalType;
  why_note?: string;
  check_in_date?: string | null;
  status?: GoalStatus;
  miss_reason?: GoalMissReason | null;
  reflection_note?: string;
}

export interface ReviewGoalResponse {
  id: number;
  target_year: number;
  title: string;
  category: string;
  goal_type: GoalType;
  why_note: string;
  check_in_date: string | null;
  status: GoalStatus;
  miss_reason: GoalMissReason | null;
  reflection_note: string;
  linked_schedule_id: number | null;
  linked_habit_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface AnnualFinanceBundle {
  firefly_available: boolean;
  base_currency: string;
  currency_totals: Array<{
    currency: string;
    total_spent: number;
    total_income: number;
    net_savings: number;
  }>;
  consolidated: ConsolidatedFinanceOverview | null;
  monthly_series: MonthlyTrendPoint[];
  top_categories_base: Array<{ name: string; amount: number; pct: number }>;
  investments: InvestmentAccountValuation[];
}

export interface AnnualReviewStats {
  year?: number;
  start_date?: string;
  end_date?: string;
  finance?: AnnualFinanceBundle;
  focus?: {
    total_sessions: number;
    total_minutes: number;
    total_hours: number;
    top_focus_tasks: Array<{ title: string; minutes: number }>;
  };
  habits?: {
    active_days: number;
    total_checkins: number;
    longest_streak: number;
    per_habit: Array<{ habit_id: number; name: string; icon: string; active_days: number; longest_streak: number }>;
  };
  diary?: {
    total_entries: number;
    mood_counts: Record<string, number>;
  };
  schedules?: {
    total_items: number;
    completed_items: number;
    categories: Array<{ category: string; count: number; minutes: number; pct: number }>;
  };
}

export interface AnnualAiSummary {
  quarterly_highlights?: Record<string, string>;
  dimensions?: {
    work_study?: string;
    health_energy?: string;
    relationships?: string;
    self_investment?: string;
  };
  goals_review?: string;
  recurring_patterns?: string[];
  suggested_next_goals?: string[];
}

export interface AnnualReviewListItem {
  id: number;
  review_year: number;
  start_date: string;
  end_date: string;
  persona_id: number | null;
  answered_count: number;
  generated_at: string;
  updated_at: string;
}

export interface AnnualReviewResponse {
  id: number;
  review_year: number;
  start_date: string;
  end_date: string;
  persona_id: number | null;
  persona_name: string | null;
  stats: AnnualReviewStats;
  ai_summary: AnnualAiSummary;
  companion_letter: string;
  reflection_synthesis_md: string;
  answers: Record<string, string>;
  answered_count: number;
  question_clues: Record<string, string[]>;
  goals_current_year: ReviewGoalResponse[];
  goals_next_year: ReviewGoalResponse[];
  generated_at: string;
  updated_at: string;
}

export interface AnnualReviewExportResponse {
  review_year: number;
  filename: string;
  markdown: string;
}

export const annualReviewApi = {
  getQuestions: () =>
    request<AnnualQuestionsCatalogResponse>("/api/v1/reports/annual/questions"),

  listReviews: () =>
    request<AnnualReviewListItem[]>("/api/v1/reports/annual"),

  getReview: (year: number) =>
    request<AnnualReviewResponse>(`/api/v1/reports/annual/${year}`),

  generateReview: (year: number, payload: AnnualReviewGenerateRequest = {}) =>
    request<AnnualReviewResponse>(`/api/v1/reports/annual/${year}/generate`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  saveAnswers: (year: number, answers: AnnualAnswerEntry[]) =>
    request<AnnualReviewResponse>(`/api/v1/reports/annual/${year}/answers`, {
      method: "PUT",
      body: JSON.stringify({ answers }),
    }),

  synthesizeReflections: (year: number, personaId?: number | null) =>
    request<AnnualReviewResponse>(`/api/v1/reports/annual/${year}/synthesize`, {
      method: "POST",
      body: JSON.stringify({ persona_id: personaId ?? null }),
    }),

  exportMarkdown: async (year: number): Promise<AnnualReviewExportResponse> => {
    const res = await request<AnnualReviewExportResponse>(`/api/v1/reports/annual/${year}/export`);
    const blob = new Blob([res.markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = res.filename || `wasat-annual-review-${year}.md`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    return res;
  },

  listGoals: (year?: number) =>
    request<ReviewGoalResponse[]>(
      year !== undefined ? `/api/v1/reports/goals?year=${year}` : "/api/v1/reports/goals"
    ),

  createGoal: (payload: ReviewGoalCreate) =>
    request<ReviewGoalResponse>("/api/v1/reports/goals", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateGoal: (goalId: number, payload: ReviewGoalUpdate) =>
    request<ReviewGoalResponse>(`/api/v1/reports/goals/${goalId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteGoal: (goalId: number) =>
    request<void>(`/api/v1/reports/goals/${goalId}`, { method: "DELETE" }),

  linkGoalToSchedule: (goalId: number, payload: { remind_at?: string | null; title?: string | null } = {}) =>
    request<ReviewGoalResponse>(`/api/v1/reports/goals/${goalId}/link-schedule`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  linkGoalToHabit: (
    goalId: number,
    payload: {
      name?: string | null;
      frequency_type?: "daily" | "weekly";
      target_per_day?: number;
      target_per_week?: number | null;
      icon?: string;
      unit?: string;
    } = {}
  ) =>
    request<ReviewGoalResponse>(`/api/v1/reports/goals/${goalId}/link-habit`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
