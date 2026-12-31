import { request } from "./client";

export interface ScheduleItemResponse {
  id: number;
  kind: "schedule" | "todo" | "reminder";
  title: string;
  description: string;
  category: string;
  start_at: string | null;
  end_at: string | null;
  status: "pending" | "done" | "cancelled";
  remind_at: string | null;
  max_delay_hours: number;
  notified_at: string | null;
  created_at: string;
  synced_providers?: string[];
}

export interface ScheduleItemCreate {
  kind?: "schedule" | "todo" | "reminder";
  title: string;
  description?: string;
  category?: string;
  start_at?: string | null;
  end_at?: string | null;
  status?: "pending" | "done" | "cancelled";
  remind_at?: string | null;
  max_delay_hours?: number;
}

export interface ScheduleItemUpdate {
  kind?: "schedule" | "todo" | "reminder";
  title?: string;
  description?: string;
  category?: string;
  start_at?: string | null;
  end_at?: string | null;
  status?: "pending" | "done" | "cancelled";
  remind_at?: string | null;
  max_delay_hours?: number;
}

export interface TimelineCategoryStat {
  category: string;
  total_minutes: number;
  count: number;
  pct: number;
  top_titles?: string[];
}

export interface TimelineEventItem {
  id: number;
  source_type: "schedule" | "todo" | "reminder" | "pomodoro";
  title: string;
  category: string;
  status: string;
  start_at: string | null;
  end_at: string | null;
  duration_min: number;
  is_all_day?: boolean;
  synced_providers?: string[];
}

export interface TimelineResponse {
  view: "day" | "week" | "month";
  target_date: string;
  start_date: string;
  end_date: string;
  total_events: number;
  completed_events: number;
  total_focus_minutes: number;
  category_stats: TimelineCategoryStat[];
  events: TimelineEventItem[];
}

export interface PomodoroStatusResponse {
  session_id: number | null;
  task_title: string;
  duration_sec: number;
  elapsed_sec: number;
  remaining_sec: number;
  progress_pct: number;
  status: "idle" | "running" | "paused" | "completed" | "aborted";
  started_at: string | null;
  ended_at: string | null;
}

export const schedulerApi = {
  listItems: (kind?: string, status?: string) => {
    const params = new URLSearchParams();
    if (kind) params.append("kind", kind);
    if (status) params.append("status", status);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<ScheduleItemResponse[]>(`/api/v1/scheduler/items${qs}`);
  },

  getItem: (id: number) =>
    request<ScheduleItemResponse>(`/api/v1/scheduler/items/${id}`),

  createItem: (data: ScheduleItemCreate) =>
    request<ScheduleItemResponse>("/api/v1/scheduler/items", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateItem: (id: number, data: ScheduleItemUpdate) =>
    request<ScheduleItemResponse>(`/api/v1/scheduler/items/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  deleteItem: (id: number) =>
    request<void>(`/api/v1/scheduler/items/${id}`, {
      method: "DELETE",
    }),

  getTimeline: (view: "day" | "week" | "month" = "day", date?: string) => {
    const params = new URLSearchParams({ view });
    if (date) params.append("date", date);
    return request<TimelineResponse>(`/api/v1/timeline?${params.toString()}`);
  },

  startPomodoro: (task_title: string, duration_sec = 1500) =>
    request<PomodoroStatusResponse>("/api/v1/scheduler/pomodoro/start", {
      method: "POST",
      body: JSON.stringify({ task_title, duration_sec }),
    }),

  pausePomodoro: () =>
    request<PomodoroStatusResponse>("/api/v1/scheduler/pomodoro/pause", { method: "POST" }),

  resumePomodoro: () =>
    request<PomodoroStatusResponse>("/api/v1/scheduler/pomodoro/resume", { method: "POST" }),

  stopPomodoro: () =>
    request<PomodoroStatusResponse>("/api/v1/scheduler/pomodoro/stop", { method: "POST" }),

  getCurrentPomodoro: () =>
    request<PomodoroStatusResponse>("/api/v1/scheduler/pomodoro/current"),
};
