import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { currentUserKey } from "@/features/auth/hooks";
import { refreshThemeStylesheet } from "@/shared/theme/refresh-stylesheet";

import { themesApi } from "./api";

export const themesKey = ["themes"] as const;

export function useThemes() {
  return useQuery({
    queryKey: themesKey,
    queryFn: async () => (await themesApi.list()).results,
  });
}

/** Saves the user's own choice; the colors change at once, without a page reload. */
export function useSetMyTheme() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: themesApi.setMine,
    onSuccess: (user) => {
      queryClient.setQueryData(currentUserKey, user);
      refreshThemeStylesheet();
    },
  });
}
