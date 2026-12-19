import { DEFAULT_THEME_COLORS, type ThemeColors } from "./default-theme";

// The values end up inside a stylesheet served to every visitor, so only this exact shape is
// let through (the API checks it too; this is the second line of defence). Anything else, such
// as `red`, `url(...)` or `#fff;}`, could change the stylesheet. No /m flag: `$` is the very end.
const HEX_COLOR = /^#[0-9a-fA-F]{6}$/;

function isHexColor(value: unknown): value is string {
  return typeof value === "string" && HEX_COLOR.test(value);
}

function readColors(data: unknown): ThemeColors | null {
  if (typeof data !== "object" || data === null) {
    return null;
  }
  const { primary, secondary, accent } = data as Record<string, unknown>;
  if (!isHexColor(primary) || !isHexColor(secondary) || !isHexColor(accent)) {
    return null;
  }
  return { primary, secondary, accent };
}

/**
 * The stylesheet with the three base colors (see globals.css, which derives the palette from
 * them). `data` is the untrusted JSON of GET /theme; if any of the three colors is not a
 * `#rrggbb` value, the whole set falls back to the built-in colors.
 */
export function buildThemeCss(data: unknown): string {
  const colors = readColors(data) ?? DEFAULT_THEME_COLORS;
  return `:root {
  --brand-primary: ${colors.primary};
  --brand-secondary: ${colors.secondary};
  --brand-accent: ${colors.accent};
}
`;
}
