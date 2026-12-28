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
  /** The address of the payment page for an unpaid order of the current user. */
  pay: (id: number) => api.post<{ url: string }>(`/orders/${id}/pay`),
  /** Administrators only. */
  listAll: (query: AdminOrdersQuery) =>
    api.get<Page<AdminOrderRow>>(`/orders/all?${adminParams(query)}`),
  print: (id: number) => api.post<Order>(`/orders/${id}/print`),
  ship: (id: number) => api.post<Order>(`/orders/${id}/ship`),
};
