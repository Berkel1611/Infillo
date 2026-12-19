/** A set of three base colors (`#rrggbb`); the palette is derived from them in globals.css. */
export type Theme = {
  id: number;
  name: string;
  primary: string;
  secondary: string;
  accent: string;
  is_default: boolean;
};
