import type { ReactNode } from "react";

import "./wcag-demo.css";

// Route group (wcag): the folder name in parentheses is not part of the URL, it only gives
// these routes their own layout. Everything intentionally broken lives under `.wcag-demo`,
// so the rest of the app keeps its accessibility (D8).
export default function WcagLayout({ children }: { children: ReactNode }) {
  return <div className="wcag-demo">{children}</div>;
}
