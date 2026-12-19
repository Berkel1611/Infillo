import type { User } from "@/features/auth/types";
import type { Page } from "@/features/catalog/types";
import { api } from "@/shared/api/client";

import type { Theme, ThemeInput } from "./types";

export const themesApi = {
  // At most 50 themes exist, so one page of 100 holds all of them
  list: () => api.get<Page<Theme>>("/themes?page_size=100"),
  // null = follow the default theme
  setMine: (themeId: number | null) =>
    api.patch<User>("/auth/me", { theme_id: themeId }),
  // Administrators only
  create: (input: ThemeInput) => api.post<Theme>("/themes", input),
  update: (id: number, input: Partial<ThemeInput>) =>
    api.patch<Theme>(`/themes/${id}`, input),
  makeDefault: (id: number) => api.post<Theme>(`/themes/${id}/make-default`),
  remove: (id: number) => api.delete(`/themes/${id}`),
};
