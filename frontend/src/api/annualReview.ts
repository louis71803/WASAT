import { request } from "./client";
import type {
  AnnualAnswerEntry,
  AnnualQuestionsCatalogResponse,
  AnnualReviewExportResponse,
  AnnualReviewGenerateRequest,
  AnnualReviewListItem,
  AnnualReviewResponse,
  GoalBatchTreeCreate,
  GoalCoachRequest,
  GoalCoachResponse,
  GoalReflectionAnchorOut,
  ListGoalsQuery,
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

  listGoals: (yearOrQuery?: number | ListGoalsQuery) => {
    const q: ListGoalsQuery =
      typeof yearOrQuery === "number" ? { year: yearOrQuery } : (yearOrQuery ?? {});
    const params = new URLSearchParams();
    if (q.year !== undefined) params.set("year", String(q.year));
    if (q.asTree) params.set("as_tree", "true");
    if (q.includeHabitProgress) params.set("include_habit_progress", "true");
    if (q.lifeDomain) params.set("life_domain", q.lifeDomain);
    if (q.goalNature) params.set("goal_nature", q.goalNature);
    if (q.status) params.set("status", q.status);
    const qs = params.toString();
    return request<ReviewGoalResponse[]>(qs ? `/api/v1/reports/goals?${qs}` : "/api/v1/reports/goals");
  },

  getReflectionAnchor: (targetYear?: number) =>
    request<GoalReflectionAnchorOut>(
      targetYear !== undefined
        ? `/api/v1/reports/goals/reflection-anchor?target_year=${targetYear}`
        : "/api/v1/reports/goals/reflection-anchor"
    ),

  createGoal: (payload: ReviewGoalCreate) =>
    request<ReviewGoalResponse>("/api/v1/reports/goals", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  createGoalTree: (payload: GoalBatchTreeCreate) =>
    request<ReviewGoalResponse>("/api/v1/reports/goals/batch-tree", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateGoal: (goalId: number, payload: ReviewGoalUpdate) =>
    request<ReviewGoalResponse>(`/api/v1/reports/goals/${goalId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteGoal: (goalId: number, cascadeChildren = false) =>
    request<void>(
      cascadeChildren
        ? `/api/v1/reports/goals/${goalId}?cascade_children=true`
        : `/api/v1/reports/goals/${goalId}`,
      { method: "DELETE" }
    ),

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
      existing_habit_id?: number | null;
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
