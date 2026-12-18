import { WCAG_DEMO_ENABLED } from "@/shared/config/flags";

export type NavItem = { href: string; label: string };

export const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Strona główna" },
  { href: "/products", label: "Produkty" },
  // The contest page breaks WCAG on purpose, so it only appears when the flag is on
  ...(WCAG_DEMO_ENABLED ? [{ href: "/contest", label: "Konkurs" }] : []),
];
