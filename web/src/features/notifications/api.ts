import type { Page } from "@/features/catalog/types";
import { api } from "@/shared/api/client";

import type { Notification, NotificationsQuery } from "./types";

function listParams({ page, pageSize, unreadOnly }: NotificationsQuery) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  if (unreadOnly) {
    params.set("unread", "true");
  }
  return params.toString();
}

export const notificationsApi = {
  list: (query: NotificationsQuery) =>
    api.get<Page<Notification>>(`/notifications?${listParams(query)}`),
  unreadCount: () => api.get<{ count: number }>("/notifications/unread-count"),
  markRead: (id: number) => api.post<Notification>(`/notifications/${id}/read`),
  markAllRead: () => api.post<void>("/notifications/read-all"),
};
