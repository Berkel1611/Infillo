import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { useCurrentUser } from "@/features/auth/hooks";
import { notificationKeys } from "@/features/notifications/hooks";

import { commentsApi } from "./api";
import type { CommentInput } from "./types";

// Nested keys: invalidating ["comments", productId] refreshes every page for every viewer
export const commentKeys = {
  all: ["comments"] as const,
  product: (productId: number) => ["comments", productId] as const,
  pending: (page: number) => ["comments", "pending", page] as const,
  list: (productId: number, viewerId: number | null, page: number) =>
    ["comments", productId, viewerId, page] as const,
};

/** The viewer is part of the key: the author sees their own waiting comments and a guest does
 *  not, and logging in does not clear the cache, so a guest's page must not be reused. */
export function useComments(productId: number, page: number) {
  const { data: user, isPending: userPending } = useCurrentUser();
  const viewerId = user?.id ?? null;
  return useQuery({
    queryKey: commentKeys.list(productId, viewerId, page),
    queryFn: () => commentsApi.list(productId, page),
    // Not before we know who is asking: otherwise the list is fetched twice (as a guest, then
    // as the user) and the first answer flashes on the screen
    enabled: !userPending,
    // The previous page stays on screen while the next one loads
    placeholderData: keepPreviousData,
  });
}

export function usePendingComments(page: number) {
  return useQuery({
    queryKey: commentKeys.pending(page),
    queryFn: () => commentsApi.pending(page),
    placeholderData: keepPreviousData,
  });
}

// A decision changes the comment lists (it leaves the queue, it becomes public) and sends a
// notification to the author, so both are refreshed. onSettled, not onSuccess: after an error
// such as COMMENT_NOT_PENDING (someone else decided first) the list is stale too.
// The returned promise keeps the mutation pending until the data is fresh.
function useRefreshAfterDecision() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: commentKeys.all }),
      queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
    ]);
}

export function useApproveComment() {
  const refresh = useRefreshAfterDecision();
  return useMutation({
    mutationFn: (id: number) => commentsApi.approve(id),
    onSettled: refresh,
  });
}

export function useRejectComment() {
  const refresh = useRefreshAfterDecision();
  return useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) =>
      commentsApi.reject(id, reason),
    onSettled: refresh,
  });
}

export function useCreateComment(productId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CommentInput) => commentsApi.create(productId, input),
    // Returned promise: the mutation lasts until the thread is refreshed
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: commentKeys.product(productId),
      }),
  });
}
