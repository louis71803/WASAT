import { request } from "./client";
import type {
  AnnualAnswerEntry,
  AnnualQuestionsCatalogResponse,
  AnnualReviewExportResponse,
  AnnualReviewGenerateRequest,
  AnnualReviewListItem,
  AnnualReviewResponse,
  GoalCoachRequest,
  GoalCoachResponse,
  ReviewGoalCreate,
  ReviewGoalResponse,
  ReviewGoalUpdate,
} from "./annualReviewTypes";

export * from "./annualReviewTypes";

export const annualReviewApi = {
  getQuestions: (year?: number) =>
    request<AnnualQuestionsCatalogResponse>(
      year !== undefined
        ? `/api/v1/reports/annual/questions?year=${year}`
        : "/api/v1/reports/annual/questions"
    ),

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

  coachGoal: (payload: GoalCoachRequest) =>
    request<GoalCoachResponse>("/api/v1/reports/goals/coach", {
      method: "POST",
      body: JSON.stringify(payload),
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

  linkGoalToSchedule: (
    goalId: number,
    payload: { remind_at?: string | null; title?: string | null } = {}
  ) =>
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
