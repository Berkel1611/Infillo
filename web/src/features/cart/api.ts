import { api } from "@/shared/api/client";

import type { Cart } from "./types";

export const cartApi = {
  get: () => api.get<Cart>("/cart"),
  /** Adding a variant that is already in the cart raises its quantity. */
  add: (variantId: number, quantity: number) =>
    api.post<Cart>("/cart/items", { variant_id: variantId, quantity }),
  setQuantity: (itemId: number, quantity: number) =>
    api.patch<Cart>(`/cart/items/${itemId}`, { quantity }),
  remove: (itemId: number) => api.delete<Cart>(`/cart/items/${itemId}`),
};
