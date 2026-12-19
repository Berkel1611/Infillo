import type { User } from "@/features/auth/types";
import type { Page } from "@/features/catalog/types";
import { api } from "@/shared/api/client";

import type { Theme } from "./types";

export const themesApi = {
  // At most 50 themes exist, so one page of 100 holds all of them
  list: () => api.get<Page<Theme>>("/themes?page_size=100"),
  // null = follow the default theme
  setMine: (themeId: number | null) =>
    api.patch<User>("/auth/me", { theme_id: themeId }),
};
