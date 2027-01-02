export type LifeDomain =
  | "career_study"
  | "finance_assets"
  | "health_energy"
  | "self_growth"
  | "relationships"
  | "lifestyle_mind";

export type GoalNature = "milestone" | "habit" | "exploration";
export type GoalType = "annual_goal" | "monthly_experiment" | "keep_practice";
export type GoalStatus = "active" | "completed" | "adjusted" | "dropped";
export type GoalMissReason = "optimistic" | "priority" | "external" | "adjusted";

export interface GoalAdjustmentEntry {
  at: string;
  actor: "user" | "agent" | "system";
  action: string;
  reason: string;
  anchor_ref: string;
}

export interface LinkedHabitSummary {
  habit_id: number;
  name: string;
  icon: string;
  unit: string;
  current_streak: number;
  streak_unit: "day" | "week";
  today_checked_in: boolean;
  today_amount: number;
  target_per_day: number;
  total_progress: number;
  total_target: number | null;
  progress_pct: number | null;
  is_total_completed: boolean;
}

export interface GoalCoachRequest {
  target_year: number;
  title: string;
  category?: string;
  life_domain?: LifeDomain | null;
  goal_type?: GoalType;
  why_note?: string;
  persona_id?: number | null;
}

export interface GoalCoachStep {
  title: string;
  goal_type: GoalType;
  goal_nature?: GoalNature;
  category: string;
  why_note: string;
  progress_target?: number;
  suggested_check_in_days: number;
}

export interface GoalCoachParentSuggestion {
  title: string;
  why_note: string;
  life_domain: LifeDomain;
  goal_nature: GoalNature;
}

export interface GoalCoachChildSuggestion {
  title: string;
  goal_nature: GoalNature;
  goal_type: GoalType;
  why_note: string;
  progress_target: number;
  suggested_check_in_days: number;
}

export interface GoalCoachResponse {
  coach_comment: string;
  refined_title: string;
  refined_why_note: string;
  suggested_steps: GoalCoachStep[];
  parent_suggestion?: GoalCoachParentSuggestion | null;
  suggested_children?: GoalCoachChildSuggestion[];
}

export interface ReviewGoalCreate {
  target_year: number;
  parent_goal_id?: number | null;
  title: string;
  category?: string;
  life_domain?: LifeDomain | null;
  goal_type?: GoalType;
  goal_nature?: GoalNature | null;
  why_note?: string;
  check_in_date?: string | null;
  status?: GoalStatus;
  miss_reason?: GoalMissReason | null;
  reflection_note?: string;
  progress_current?: number;
  progress_target?: number;
}

export interface ReviewGoalUpdate {
  parent_goal_id?: number | null;
  title?: string;
  category?: string;
  life_domain?: LifeDomain | null;
  goal_type?: GoalType;
  goal_nature?: GoalNature | null;
  why_note?: string;
  check_in_date?: string | null;
  status?: GoalStatus;
  miss_reason?: GoalMissReason | null;
  reflection_note?: string;
  progress_current?: number;
  progress_target?: number;
  adjustment_reason?: string | null;
}

export interface GoalChildCreate {
  title: string;
  goal_type?: GoalType;
  goal_nature?: GoalNature;
  why_note?: string;
  check_in_date?: string | null;
  progress_target?: number;
}

export interface GoalBatchTreeCreate {
  target_year: number;
  title: string;
  life_domain: LifeDomain;
  category?: string | null;
  goal_nature?: GoalNature;
  goal_type?: GoalType;
  why_note?: string;
  check_in_date?: string | null;
  progress_target?: number;
  children: GoalChildCreate[];
}

export interface ReviewGoalResponse {
  id: number;
  target_year: number;
  parent_goal_id: number | null;
  title: string;
  category: string;
  life_domain: LifeDomain;
  goal_type: GoalType;
  goal_nature: GoalNature;
  why_note: string;
  check_in_date: string | null;
  status: GoalStatus;
  miss_reason: GoalMissReason | null;
  reflection_note: string;
  progress_current: number;
  progress_target: number;
  adjustment_log: GoalAdjustmentEntry[];
  linked_schedule_id: number | null;
  linked_habit_id: number | null;
  linked_habit_summary?: LinkedHabitSummary | null;
  children?: ReviewGoalResponse[];
  created_at: string;
  updated_at: string;
}

export interface GoalReflectionAnchorOut {
  target_year: number;
  source_review_year: number | null;
  has_reflection_data: boolean;
  answers_count: number;
  has_companion_letter: boolean;
  has_reflection_synthesis: boolean;
  goals_count: number;
  summary_markdown: string;
}

export interface ListGoalsQuery {
  year?: number;
  asTree?: boolean;
  includeHabitProgress?: boolean;
  lifeDomain?: LifeDomain;
  goalNature?: GoalNature;
  status?: GoalStatus;
}
