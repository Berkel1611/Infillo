import type { Page } from "@/features/catalog/types";
import { api } from "@/shared/api/client";

import type { Comment, CommentInput } from "./types";

export const commentsApi = {
  /** A page of top-level comments, each with its visible replies. */
  list: (productId: number, page: number) =>
    api.get<Page<Comment>>(`/products/${productId}/comments?page=${page}`),
  create: (productId: number, input: CommentInput) =>
    api.post<Comment>(`/products/${productId}/comments`, input),
};
