// Feature flags read from NEXT_PUBLIC_* variables.
// Next.js inlines these values into the bundle at `next build`, and only for the literal
// `process.env.NAME` form (not `process.env[name]`), so changing a flag needs a rebuild.

/** Enables the intentionally inaccessible /contest page (W-WCAG). Only the exact value "true" turns it on. */
export const WCAG_DEMO_ENABLED =
  process.env.NEXT_PUBLIC_ENABLE_WCAG_DEMO === "true";
