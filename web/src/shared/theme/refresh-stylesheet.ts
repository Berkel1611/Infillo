// Marks the links this module adds, so the next refresh can remove the previous one
const REFRESHED_ATTRIBUTE = "data-theme-refresh";

/**
 * Makes the browser fetch /theme.css again, after the visitor's theme changed (a saved choice,
 * an edited default theme, a login). The browser identifies a stylesheet by its URL, so a new
 * `?v=` is a new download; no page reload is needed and nothing typed on the page is lost.
 *
 * The new link is added after the original one (from the root layout), and the later of two
 * equal `:root` rules wins. The original link is not touched: React owns it. The previous
 * refreshed link is removed only after the new one has loaded, so the page never loses its
 * colors in between.
 */
export function refreshThemeStylesheet(): void {
  const previous = document.querySelector(`link[${REFRESHED_ATTRIBUTE}]`);
  const next = document.createElement("link");
  next.rel = "stylesheet";
  next.href = `/theme.css?v=${Date.now()}`;
  next.setAttribute(REFRESHED_ATTRIBUTE, "");
  next.addEventListener("load", () => previous?.remove());
  // A failed download must not leave a broken link in front of a working one
  next.addEventListener("error", () => next.remove());
  document.head.append(next);
}
