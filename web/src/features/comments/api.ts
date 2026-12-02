import type { Page } from "@/features/catalog/types";
import { api } from "@/shared/api/client";

import type { Comment, CommentInput, PendingComment } from "./types";

export const commentsApi = {
  /** A page of top-level comments, each with its visible replies. */
  list: (productId: number, page: number) =>
    api.get<Page<Comment>>(`/products/${productId}/comments?page=${page}`),
  create: (productId: number, input: CommentInput) =>
    api.post<Comment>(`/products/${productId}/comments`, input),
  /** Comments waiting for a decision, limited to the moderator's categories (admin: all). */
  pending: (page: number) =>
    api.get<Page<PendingComment>>(`/comments/pending?page=${page}`),
  approve: (id: number) => api.post<Comment>(`/comments/${id}/approve`),
  /** An empty reason is not sent: the API treats it as "no reason". */
  reject: (id: number, reason: string) =>
    api.post<Comment>(`/comments/${id}/reject`, reason ? { reason } : {}),
};
