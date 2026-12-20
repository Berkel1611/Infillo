import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { ContestHero } from "@/features/contest/components/ContestHero";
import { ContestMenu } from "@/features/contest/components/ContestMenu";
import { ContestPopups } from "@/features/contest/components/ContestPopups";
import { EntryForm } from "@/features/contest/components/EntryForm";
import { HowToJoin } from "@/features/contest/components/HowToJoin";
import { KeyboardTrapPanel } from "@/features/contest/components/KeyboardTrapPanel";
import { PrizeCards } from "@/features/contest/components/PrizeCards";
import { SubmissionList } from "@/features/contest/components/SubmissionList";
import { TabOrderDemo } from "@/features/contest/components/TabOrderDemo";
import { WCAG_DEMO_ENABLED } from "@/shared/config/flags";

export const metadata: Metadata = { title: "Konkurs" };

export default function ContestPage() {
  // Without the flag the page does not exist (404), see D8
  if (!WCAG_DEMO_ENABLED) notFound();

  return (
    // The whole page sits on white, so every grey text on it has a known contrast
    <div className="wcag-surface mx-auto max-w-6xl px-4 py-8">
      <ContestMenu />
      <ContestPopups />
      <ContestHero />
      <PrizeCards />
      <HowToJoin />
      <SubmissionList />
      <TabOrderDemo />
      <EntryForm />
      <KeyboardTrapPanel />
    </div>
  );
}
