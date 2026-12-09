import type { Metadata } from "next";
import { Suspense } from "react";

import { RoleGate } from "@/features/auth/components/RoleGate";
import { ProductImagesPage } from "@/features/gallery/components/ProductImagesPage";
import { PageSpinner } from "@/shared/layout/page-states";

export const metadata: Metadata = { title: "Zdjęcia produktu" };

export default function ProductImagesRoute() {
  // The id is read in the client component (useParams), so the shell stays static
  return (
    <RoleGate roles={["moderator", "admin"]}>
      <Suspense fallback={<PageSpinner />}>
        <ProductImagesPage />
      </Suspense>
    </RoleGate>
  );
}
