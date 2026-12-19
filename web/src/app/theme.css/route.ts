import type { NextRequest } from "next/server";

import { buildThemeCss } from "@/shared/theme/theme-css";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
// The stylesheet blocks the first paint, so a slow API must not hold the page for long
const TIMEOUT_MS = 2000;

/**
 * /theme.css: the three base colors of the theme of whoever asks (D17, D65). The browser's
 * cookie is passed on to the API, which decides: the user's chosen theme or the default one.
 * Any failure gives the built-in colors, so the page always has a stylesheet.
 */
export async function GET(request: NextRequest) {
  let data: unknown = null;
  try {
    const cookie = request.headers.get("cookie");
    const response = await fetch(`${API_URL}/theme`, {
      headers: { Accept: "application/json", ...(cookie && { cookie }) },
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (response.ok) {
      data = await response.json();
    }
  } catch {
    // API down, timeout or not JSON: buildThemeCss falls back to the built-in colors
  }

  return new Response(buildThemeCss(data), {
    headers: {
      "Content-Type": "text/css; charset=utf-8",
      // The theme differs per visitor and changes after a save, so it is never reused
      "Cache-Control": "no-store",
    },
  });
}
