import { request } from "./client";

export interface DiaryEntryResponse {
  id: number;
  entry_date: string;
  title: string;
  mood: string;
  content: string;
  tags: string[];
  source: string;
  agent_feedback?: string | null;
  feedback_updated_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface DiaryEntryCreate {
  entry_date: string;
  title?: string;
  mood?: string;
  content: string;
  tags?: string[];
  source?: string;
  request_feedback?: boolean;
}

export interface DiaryEntryUpdate {
  entry_date?: string;
  title?: string;
  mood?: string;
  content?: string;
  tags?: string[];
  request_feedback?: boolean;
}

export interface MonthlyDiarySummary {
  month: string;
  total_entries: number;
  mood_counts: Record<string, number>;
  top_tags: Array<{ tag: string; count: number }>;
  highlights: Array<{ date: string; title: string; mood: string; snippet: string }>;
}

export const diaryApi = {
  list: (params?: { month?: string; q?: string; mood?: string; limit?: number }) => {
    const qry = new URLSearchParams();
    if (params?.month) qry.set("month", params.month);
    if (params?.q) qry.set("q", params.q);
    if (params?.mood) qry.set("mood", params.mood);
    if (params?.limit) qry.set("limit", String(params.limit));
    const qs = qry.toString();
    return request<DiaryEntryResponse[]>(`/api/v1/diary${qs ? `?${qs}` : ""}`);
  },

  get: (id: number) => request<DiaryEntryResponse>(`/api/v1/diary/${id}`),

  create: (payload: DiaryEntryCreate) =>
    request<DiaryEntryResponse>("/api/v1/diary", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  update: (id: number, payload: DiaryEntryUpdate) =>
    request<DiaryEntryResponse>(`/api/v1/diary/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  remove: (id: number) =>
    request<void>(`/api/v1/diary/${id}`, {
      method: "DELETE",
    }),

  requestFeedback: (id: number) =>
    request<DiaryEntryResponse>(`/api/v1/diary/${id}/feedback`, {
      method: "POST",
    }),

  getMonthlySummary: (month: string) =>
    request<MonthlyDiarySummary>(`/api/v1/diary/summary/${month}`),
};
