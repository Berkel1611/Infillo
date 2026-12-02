import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { notificationsApi } from "./api";
import type { NotificationsQuery } from "./types";

const POLL_INTERVAL_MS = 30_000;

// Nested keys: invalidating ["notifications"] refreshes the list and the counter together
export const notificationKeys = {
  all: ["notifications"] as const,
  list: (query: NotificationsQuery) =>
    ["notifications", "list", query] as const,
  unreadCount: ["notifications", "unread-count"] as const,
};

/** `enabled: false` keeps the list from loading until it is needed (e.g. a closed popover). */
export function useNotifications(
  query: NotificationsQuery,
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: notificationKeys.list(query),
    queryFn: () => notificationsApi.list(query),
    enabled: options?.enabled ?? true,
    // The previous page stays on screen while the next one loads
    placeholderData: keepPreviousData,
  });
}

/** Polling instead of a live connection: the counter is re-fetched every 30 s in the
 *  background (only while the tab is visible) and when the user returns to the tab. */
export function useUnreadCount() {
  return useQuery({
    queryKey: notificationKeys.unreadCount,
    queryFn: async () => (await notificationsApi.unreadCount()).count,
    refetchInterval: POLL_INTERVAL_MS,
    refetchOnWindowFocus: true,
  });
}

export function useMarkRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => notificationsApi.markRead(id),
    // Returned promise: the mutation lasts until the list and the counter are fresh
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
  });
}

export function useMarkAllRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
  });
}
