import type { Metadata } from "next";
import { Suspense } from "react";

import { RoleGate } from "@/features/auth/components/RoleGate";
import { SliderEditorPage } from "@/features/gallery/components/SliderEditorPage";
import { PageSpinner } from "@/shared/layout/page-states";

export const metadata: Metadata = { title: "Slider produktu" };

export default function ProductSliderRoute() {
  // The id is read in the client component (useParams), so the shell stays static
  return (
    <RoleGate roles={["moderator", "admin"]}>
      <Suspense fallback={<PageSpinner />}>
        <SliderEditorPage />
      </Suspense>
    </RoleGate>
  );
}
