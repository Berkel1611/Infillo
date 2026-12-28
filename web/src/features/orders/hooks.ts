import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { cartKeys } from "@/features/cart/hooks";
import { catalogKeys } from "@/features/catalog/hooks";
import { notificationKeys } from "@/features/notifications/hooks";

import { ordersApi } from "./api";
import type { AdminOrdersQuery, PlaceOrderInput } from "./types";

// Nested, so one invalidation of ["orders"] refreshes lists and details together
export const orderKeys = {
  all: ["orders"] as const,
  list: (page: number) => ["orders", "list", page] as const,
  detail: (id: number) => ["orders", "detail", id] as const,
  adminList: (query: AdminOrdersQuery) => ["orders", "all", query] as const,
};

// --- queries ---

export function useOrders(page: number) {
  return useQuery({
    queryKey: orderKeys.list(page),
    queryFn: () => ordersApi.list(page),
    placeholderData: keepPreviousData,
  });
}

/** `id` null (a malformed address) means "do not ask". With `waitForPayment` an unpaid order
 *  is asked about again every 2 s: the payment is reported to the server, not to the browser. */
export function useOrder(id: number | null, { waitForPayment = false } = {}) {
  return useQuery({
    queryKey: orderKeys.detail(id ?? 0),
    queryFn: () => ordersApi.get(id as number),
    enabled: id !== null,
    refetchInterval: (query) =>
      waitForPayment && query.state.data?.status === "awaiting_payment"
        ? 2000
        : false,
  });
}

/** Administrators only: the caller keeps the page behind a `RoleGate`. */
export function useAllOrders(query: AdminOrdersQuery) {
  return useQuery({
    queryKey: orderKeys.adminList(query),
    queryFn: () => ordersApi.listAll(query),
    placeholderData: keepPreviousData,
  });
}

// --- mutations ---

/** After placing an order four things changed at once: the cart is empty, there is a new
 *  order, stock went down (product lists and details show it) and administrators got a
 *  notification. onSettled, not onSuccess: after a refusal (say, stock ran out meanwhile) the
 *  cached cart and stock are stale as well. The refetches are not awaited: TanStack Query would
 *  hold the success state (and the callbacks of the caller) back until they finish. */
export function usePlaceOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: PlaceOrderInput) => ordersApi.place(input),
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: cartKeys.all });
      void queryClient.invalidateQueries({ queryKey: orderKeys.all });
      void queryClient.invalidateQueries({ queryKey: catalogKeys.products });
      void queryClient.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
}

export function usePayOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => ordersApi.pay(id),
    // A refusal means our copy is stale: paid meanwhile, or cancelled and the stock returned
    onError: () => {
      void queryClient.invalidateQueries({ queryKey: orderKeys.all });
      void queryClient.invalidateQueries({ queryKey: catalogKeys.products });
    },
  });
}

function useStatusMutation(
  action: (id: number) => ReturnType<typeof ordersApi.print>,
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: action,
    // onSettled: after a 409 (another administrator was faster) the list is stale too
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: orderKeys.all }),
        queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
      ]),
  });
}

export function usePrintOrder() {
  return useStatusMutation(ordersApi.print);
}

export function useShipOrder() {
  return useStatusMutation(ordersApi.ship);
}
