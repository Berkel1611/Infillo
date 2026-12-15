import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useCurrentUser } from "@/features/auth/hooks";

import { cartApi } from "./api";

// The viewer's id is part of the key (D45): a cart cached for one account is never shown to
// another one that signs in on the same page without a reload
export const cartKeys = {
  all: ["cart"] as const,
  mine: (userId: number) => ["cart", userId] as const,
};

/** The signed-in user's cart; a guest has none, so nothing is requested. */
export function useCart() {
  const { data: user } = useCurrentUser();
  return useQuery({
    queryKey: cartKeys.mine(user?.id ?? 0),
    queryFn: cartApi.get,
    enabled: Boolean(user),
  });
}

// Every cart endpoint answers with the whole cart, so a success replaces the cached copy at
// once. After an error (say, stock that ran out) the copy may be stale, so it is re-read.
function useCartMutationOptions() {
  const queryClient = useQueryClient();
  const { data: user } = useCurrentUser();
  return {
    onSuccess: (cart: Awaited<ReturnType<typeof cartApi.get>>) =>
      queryClient.setQueryData(cartKeys.mine(user?.id ?? 0), cart),
    onError: () => queryClient.invalidateQueries({ queryKey: cartKeys.all }),
  };
}

export function useAddToCart() {
  return useMutation({
    mutationFn: ({
      variantId,
      quantity,
    }: {
      variantId: number;
      quantity: number;
    }) => cartApi.add(variantId, quantity),
    ...useCartMutationOptions(),
  });
}

export function useSetQuantity() {
  return useMutation({
    mutationFn: ({ itemId, quantity }: { itemId: number; quantity: number }) =>
      cartApi.setQuantity(itemId, quantity),
    ...useCartMutationOptions(),
  });
}

export function useRemoveItem() {
  return useMutation({
    mutationFn: (itemId: number) => cartApi.remove(itemId),
    ...useCartMutationOptions(),
  });
}
