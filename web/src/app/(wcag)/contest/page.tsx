import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { WCAG_DEMO_ENABLED } from "@/shared/config/flags";

export const metadata: Metadata = { title: "Konkurs" };

export default function ContestPage() {
  // Without the flag the page does not exist (404), see D8
  if (!WCAG_DEMO_ENABLED) notFound();

  // Placeholder: sections and violations come in the next task
  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="text-3xl font-semibold">Konkurs Infillo</h1>
    </div>
  );
}
