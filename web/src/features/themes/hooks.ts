import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { currentUserKey } from "@/features/auth/hooks";
import { refreshThemeStylesheet } from "@/shared/theme/refresh-stylesheet";

import { themesApi } from "./api";
import type { ThemeInput } from "./types";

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

/**
 * After an administrator changes a theme the list is stale, and the colors on this page may
 * be stale too (the edited theme can be the one this administrator sees). The current user is
 * stale as well: deleting the theme they had chosen resets their `theme_id` on the server.
 * Other visitors get the change on their next page load.
 */
function useAfterThemeChange() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: themesKey });
    void queryClient.invalidateQueries({ queryKey: currentUserKey });
    refreshThemeStylesheet();
  };
}

/** Creates a theme, or edits the one with `id`. */
export function useSaveTheme() {
  const afterChange = useAfterThemeChange();
  return useMutation({
    mutationFn: ({ id, input }: { id?: number; input: ThemeInput }) =>
      id === undefined ? themesApi.create(input) : themesApi.update(id, input),
    onSuccess: afterChange,
  });
}

export function useMakeDefaultTheme() {
  const afterChange = useAfterThemeChange();
  return useMutation({
    mutationFn: themesApi.makeDefault,
    onSuccess: afterChange,
  });
}

export function useDeleteTheme() {
  const afterChange = useAfterThemeChange();
  return useMutation({
    mutationFn: themesApi.remove,
    onSuccess: afterChange,
  });
}
