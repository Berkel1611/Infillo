import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { notificationKeys } from "@/features/notifications/hooks";

import { categoriesApi, productsApi } from "./api";
import type {
  CategoryInput,
  ProductInput,
  ProductsQuery,
  ProductStatus,
} from "./types";

// Keys are nested on purpose: invalidating ["products"] refreshes lists and details together
export const catalogKeys = {
  categories: ["categories"] as const,
  tree: ["categories", "tree"] as const,
  managedCategories: ["categories", "managed"] as const,
  moderators: (id: number) => ["categories", "moderators", id] as const,
  moderatorAccounts: ["categories", "moderator-accounts"] as const,
  products: ["products"] as const,
  list: (query: ProductsQuery) => ["products", "list", query] as const,
  managedList: (query: ProductsQuery) =>
    ["products", "managed", query] as const,
  product: (id: number) => ["products", "detail", id] as const,
  pending: (page: number) => ["products", "pending", page] as const,
};

// --- queries ---

export function useCategories() {
  return useQuery({
    queryKey: catalogKeys.tree,
    queryFn: categoriesApi.tree,
  });
}

export function useManagedCategories() {
  return useQuery({
    queryKey: catalogKeys.managedCategories,
    queryFn: categoriesApi.managed,
  });
}

export function useCategoryModerators(id: number | null) {
  return useQuery({
    queryKey: catalogKeys.moderators(id ?? 0),
    queryFn: () => categoriesApi.moderators(id as number),
    enabled: id !== null,
  });
}

/** All accounts with the moderator role: the choices in the assignment dialog. */
export function useModeratorAccounts() {
  return useQuery({
    queryKey: catalogKeys.moderatorAccounts,
    queryFn: async () => (await categoriesApi.moderatorAccounts()).results,
  });
}

export function useProducts(query: ProductsQuery) {
  return useQuery({
    queryKey: catalogKeys.list(query),
    queryFn: () => productsApi.list(query),
    // The previous page stays on screen while the next one loads
    placeholderData: keepPreviousData,
  });
}

export function useManagedProducts(query: ProductsQuery) {
  return useQuery({
    queryKey: catalogKeys.managedList(query),
    queryFn: () => productsApi.managed(query),
    placeholderData: keepPreviousData,
  });
}

/** The admin's queue of products waiting for approval. */
export function usePendingProducts(page: number) {
  return useQuery({
    queryKey: catalogKeys.pending(page),
    queryFn: () => productsApi.pending(page),
    placeholderData: keepPreviousData,
  });
}

/** `id` null (a malformed address) means "do not ask the API". */
export function useProduct(id: number | null) {
  return useQuery({
    queryKey: catalogKeys.product(id ?? 0),
    queryFn: () => productsApi.get(id as number),
    enabled: id !== null,
  });
}

// --- mutations ---

export function useSaveProduct() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      input,
    }: {
      id?: number;
      input: Partial<ProductInput>;
    }) =>
      id === undefined
        ? productsApi.create(input as ProductInput)
        : productsApi.update(id, input),
    // Returned promise: the mutation lasts until the lists are refreshed
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: catalogKeys.products }),
  });
}

// A status change moves the product between lists (queue, public list) and sends notifications,
// so products and notifications are refreshed. onSettled, not onSuccess: after a 409 (someone
// else decided first) the lists are stale too. The returned promise keeps the mutation pending
// until the data is fresh.
function useRefreshAfterStatusChange() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: catalogKeys.products }),
      queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
    ]);
}

export function useSubmitProduct() {
  const refresh = useRefreshAfterStatusChange();
  return useMutation({
    mutationFn: (id: number) => productsApi.submit(id),
    onSettled: refresh,
  });
}

export function usePublishProduct() {
  const refresh = useRefreshAfterStatusChange();
  return useMutation({
    mutationFn: ({
      id,
      expectedStatus,
    }: {
      id: number;
      expectedStatus: ProductStatus;
    }) => productsApi.publish(id, expectedStatus),
    onSettled: refresh,
  });
}

export function useUnpublishProduct() {
  const refresh = useRefreshAfterStatusChange();
  return useMutation({
    mutationFn: (id: number) => productsApi.unpublish(id),
    onSettled: refresh,
  });
}

export function useRejectProduct() {
  const refresh = useRefreshAfterStatusChange();
  return useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) =>
      productsApi.reject(id, reason),
    onSettled: refresh,
  });
}

export function useSaveCategory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id?: number; input: CategoryInput }) =>
      id === undefined
        ? categoriesApi.create(input)
        : categoriesApi.update(id, input),
    // Products show the category name, so their lists are stale too
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: catalogKeys.categories }),
        queryClient.invalidateQueries({ queryKey: catalogKeys.products }),
      ]),
  });
}

export function useDeleteCategory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => categoriesApi.remove(id),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: catalogKeys.categories }),
  });
}

export function useSetModerators() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      moderatorIds,
    }: {
      id: number;
      moderatorIds: number[];
    }) => categoriesApi.setModerators(id, moderatorIds),
    onSuccess: (_moderators, { id }) =>
      queryClient.invalidateQueries({ queryKey: catalogKeys.moderators(id) }),
  });
}
