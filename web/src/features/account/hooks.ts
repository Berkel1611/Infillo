import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { currentUserKey } from "@/features/auth/hooks";

import { accountApi } from "./api";

const addressKey = ["account", "address"] as const;
const socialKey = ["account", "social"] as const;

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: accountApi.updateProfile,
    // The header menu reads the same cached user
    onSuccess: (user) => queryClient.setQueryData(currentUserKey, user),
  });
}

export function useAddress() {
  return useQuery({ queryKey: addressKey, queryFn: accountApi.getAddress });
}

export function useSaveAddress() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: accountApi.saveAddress,
    onSuccess: (address) => queryClient.setQueryData(addressKey, address),
  });
}

export function useSocialAccounts() {
  return useQuery({
    queryKey: socialKey,
    queryFn: accountApi.getSocialAccounts,
  });
}

export function useUnlinkSocialAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: accountApi.unlinkSocialAccount,
    // Also after an error (e.g. already disconnected in another tab): show the real state
    onSettled: () => queryClient.invalidateQueries({ queryKey: socialKey }),
  });
}
