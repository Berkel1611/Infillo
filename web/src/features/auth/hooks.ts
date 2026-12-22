import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError } from "@/shared/api/client";
import { refreshThemeStylesheet } from "@/shared/theme/refresh-stylesheet";

import { authApi } from "./api";
import { fetchCsrfToken } from "./social";
import type { User } from "./types";

export const currentUserKey = ["auth", "me"] as const;

async function fetchCurrentUser(): Promise<User | null> {
  try {
    return await authApi.me();
  } catch (error) {
    // 401 is not an error here - it means "nobody is logged in"
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }
}

export function useCurrentUser() {
  return useQuery({ queryKey: currentUserKey, queryFn: fetchCurrentUser });
}

/** The token a plain HTML form must send to the API (portal login and connect forms). */
export function useCsrfToken() {
  return useQuery({
    queryKey: ["auth", "csrf"],
    queryFn: fetchCsrfToken,
    // A token is cheap and the cookie behind it may have changed: never reuse an old one
    staleTime: 0,
    gcTime: 0,
    // Logging in or connecting in another tab replaces the token: fetch it again on return
    refetchOnWindowFocus: "always",
    // A 4xx will not fix itself; a network hiccup might
    retry: (count, error) =>
      count < 2 &&
      !(error instanceof ApiError && error.status >= 400 && error.status < 500),
  });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authApi.login,
    onSuccess: (user) => {
      queryClient.setQueryData(currentUserKey, user);
      // The guest stylesheet had the default theme; the user may have chosen another
      refreshThemeStylesheet();
    },
  });
}

export function useRegister() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authApi.register,
    onSuccess: (user) => queryClient.setQueryData(currentUserKey, user),
  });
}

export function useLogout() {
  return useMutation({
    mutationFn: authApi.logout,
    // A full page load drops everything cached for the signed-out user and
    // cannot race with AuthGuard (which would send us to /login?next=...)
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    onSuccess: () => window.location.assign("/"),
  });
}
