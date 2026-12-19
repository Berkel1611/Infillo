/** A set of three base colors (`#rrggbb`); the palette is derived from them in globals.css. */
export type Theme = {
  id: number;
  name: string;
  primary: string;
  secondary: string;
  accent: string;
  is_default: boolean;
};

/** What an administrator enters; the server also lowercases the colors. */
export type ThemeInput = {
  name: string;
  primary: string;
  secondary: string;
  accent: string;
};

/** Same limit as MAX_THEMES in the API. */
export const MAX_THEMES = 50;
