import { request } from "./client";

export type NotificationStatus = "pending" | "done" | "dismissed" | "expired";
export type NotificationAckStatus = "done" | "dismissed";

export interface NotificationItem {
  id: number;
  source_type: string;
  source_id?: number | null;
  title: string;
  message: string;
  avatar_mood: string;
  status: NotificationStatus;
  ack_channel?: string | null;
  created_at: string;
  expires_at?: string | null;
  responded_at?: string | null;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  pending_count: number;
}

export interface SourceTypeStats {
  total: number;
  done: number;
  dismissed: number;
  expired: number;
  pending: number;
  completion_rate: number;
}

export interface NotificationStatsResponse {
  days: number;
  total: number;
  done: number;
  dismissed: number;
  expired: number;
  pending: number;
  completion_rate: number;
  by_source_type: Record<string, SourceTypeStats>;
}

export const notificationsApi = {
  list: (status: "all" | NotificationStatus = "all", limit = 30) =>
    request<NotificationListResponse>(
      `/api/v1/notifications?status=${encodeURIComponent(status)}&limit=${limit}`
    ),

  ack: (id: number, status: NotificationAckStatus, channel: "web" | "discord" | "cubic" = "web") =>
    request<NotificationItem>(`/api/v1/notifications/${id}/ack`, {
      method: "POST",
      body: JSON.stringify({ status, channel }),
    }),

  getStats: (days = 30) =>
    request<NotificationStatsResponse>(`/api/v1/notifications/stats?days=${days}`),
};
