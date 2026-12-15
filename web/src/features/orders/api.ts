import type { Page } from "@/features/catalog/types";
import { api } from "@/shared/api/client";

import type {
  AdminOrderRow,
  AdminOrdersQuery,
  Order,
  OrderRow,
  PlaceOrderInput,
} from "./types";

function adminParams({ status, page }: AdminOrdersQuery): string {
  const params = new URLSearchParams({ page: String(page) });
  if (status !== null) {
    params.set("status", status);
  }
  return params.toString();
}

export const ordersApi = {
  place: (input: PlaceOrderInput) => api.post<Order>("/orders", input),
  list: (page: number) => api.get<Page<OrderRow>>(`/orders?page=${page}`),
  get: (id: number) => api.get<Order>(`/orders/${id}`),
  /** Administrators only. */
  listAll: (query: AdminOrdersQuery) =>
    api.get<Page<AdminOrderRow>>(`/orders/all?${adminParams(query)}`),
  print: (id: number) => api.post<Order>(`/orders/${id}/print`),
  ship: (id: number) => api.post<Order>(`/orders/${id}/ship`),
};
