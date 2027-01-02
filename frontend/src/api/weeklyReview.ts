import { request } from "./client";
import type { ReviewGoalResponse } from "./goalsTypes";

export type TriageActionType = "complete" | "update" | "postpone" | "delete" | "keep";
export type GoalProposalAction = "keep_on_track" | "adjust_pace" | "update_note" | "mark_done";
export type GoalProposalStatus = "pending" | "approved" | "dismissed";

export interface WeeklyTriageProposal {
  schedule_id: number;
  title: string;
  description: string;
  kind: string;
  due_or_created: string;
  overdue_days: number;
  suggested_action: TriageActionType;
  suggested_title: string | null;
  suggested_description: string | null;
  suggested_date: string | null;
  reason: string;
  applied_action: TriageActionType | null;
}

export interface WeeklyGoalProposal {
  goal_id: number;
  goal_title: string;
  parent_title: string | null;
  suggested_action: GoalProposalAction;
  suggested_note: string | null;
  suggested_progress: number | null;
  anchor_check: string;
  status: GoalProposalStatus;
}

export interface WeeklyHabitStat {
  habit_id: number;
  name: string;
  icon: string;
  unit: string;
  frequency_type: string;
  week_checkins: number;
  week_amount: number;
  week_target: number;
  completion_pct: number;
  current_streak: number;
  total_progress: number;
  total_target: number | null;
  progress_pct: number | null;
}

export interface WeeklyHabitEntryHighlight {
  entry_id: number;
  habit_id: number;
  habit_name: string;
  habit_icon: string;
  unit: string;
  log_date: string;
  amount: number;
  summary: string;
  content_md: string;
  metrics: Record<string, unknown>;
  total_progress: number | null;
  total_target: number | null;
  progress_pct: number | null;
}

export interface WeeklyNextItem {
  id: number;
  kind: string;
  title: string;
  category: string;
  start_at: string | null;
  remind_at: string | null;
  status: string;
}

export interface WeeklyStatsBundle {
  completed_schedules: number;
  completed_todos: number;
  pomodoro_sessions: number;
  pomodoro_minutes: number;
  habit_stats: WeeklyHabitStat[];
  habit_entry_highlights: WeeklyHabitEntryHighlight[];
  active_goals_tree: ReviewGoalResponse[];
}

export interface WeeklyReviewListItem {
  id: number;
  week_id: string;
  start_date: string;
  end_date: string;
  persona_id: number | null;
  has_summary: boolean;
  has_reflection: boolean;
  updated_at: string;
}

export interface WeeklyReviewOut {
  id: number;
  week_id: string;
  start_date: string;
  end_date: string;
  persona_id: number | null;
  persona_name: string | null;
  stats: WeeklyStatsBundle;
  triage_proposals: WeeklyTriageProposal[];
  goal_proposals: WeeklyGoalProposal[];
  next_week_preview: WeeklyNextItem[];
  companion_summary: string;
  user_reflection: string;
  created_at: string;
  updated_at: string;
}

export interface WeeklyTriageActionItem {
  schedule_id: number;
  action: TriageActionType;
  title?: string | null;
  description?: string | null;
  postpone_date?: string | null;
}

export interface WeeklyTriageApplyResponse {
  applied_count: number;
  failed_ids: number[];
  review: WeeklyReviewOut;
}

export const weeklyReviewApi = {
  list: (limit = 16) =>
    request<WeeklyReviewListItem[]>(`/api/v1/reports/weekly/list?limit=${limit}`),

  getCurrent: () => request<WeeklyReviewOut>("/api/v1/reports/weekly/current"),

  getWeek: (weekId: string) =>
    request<WeeklyReviewOut>(`/api/v1/reports/weekly/${encodeURIComponent(weekId)}`),

  generate: (weekId: string, personaId?: number | null) =>
    request<WeeklyReviewOut>(`/api/v1/reports/weekly/${encodeURIComponent(weekId)}/generate`, {
      method: "POST",
      body: JSON.stringify({ persona_id: personaId ?? null }),
    }),

  saveReflection: (
    weekId: string,
    payload: { user_reflection: string; create_next_week_todo?: boolean; todo_title?: string | null }
  ) =>
    request<WeeklyReviewOut>(`/api/v1/reports/weekly/${encodeURIComponent(weekId)}/reflection`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  applyTriage: (weekId: string, actions: WeeklyTriageActionItem[]) =>
    request<WeeklyTriageApplyResponse>(
      `/api/v1/reports/weekly/${encodeURIComponent(weekId)}/triage/apply`,
      {
        method: "POST",
        body: JSON.stringify({ actions }),
      }
    ),

  applyGoalProposal: (
    weekId: string,
    payload: {
      proposal_index: number;
      decision: "approved" | "dismissed";
      custom_note?: string | null;
      custom_progress?: number | null;
    }
  ) =>
    request<WeeklyReviewOut>(`/api/v1/reports/weekly/${encodeURIComponent(weekId)}/goals/apply`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
