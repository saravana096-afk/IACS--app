import client from "./client";

export interface NotificationOut {
  id: number;
  case_id: number;
  message: string;
  is_read: boolean;
  created_at: string;
}

export const notificationsApi = {
  list: () => client.get<NotificationOut[]>("/notifications").then((r) => r.data),
  markRead: (id: number) => client.post(`/notifications/${id}/read`),
  markAllRead: () => client.post("/notifications/read-all"),
};
