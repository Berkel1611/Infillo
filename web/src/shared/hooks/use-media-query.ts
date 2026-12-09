import { useSyncExternalStore } from "react";

/**
 * Follows a CSS media query. `useSyncExternalStore` is the React way to read an external
 * source (here: the browser) without setState in an effect. The server and the first client
 * render both see `false`, so hydration never mismatches.
 */
export function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (onChange) => {
      const list = window.matchMedia(query);
      list.addEventListener("change", onChange);
      return () => list.removeEventListener("change", onChange);
    },
    () => window.matchMedia(query).matches,
    () => false,
  );
}
