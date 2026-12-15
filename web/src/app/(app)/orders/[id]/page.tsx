import type { Metadata } from "next";
import { Suspense } from "react";

import { OrderDetailPage } from "@/features/orders/components/OrderDetailPage";
import { PageSpinner } from "@/shared/layout/page-states";

export const metadata: Metadata = { title: "Zamówienie" };

export default function OrderRoute() {
  // The id is read in the client component (useParams), so the shell stays static
  return (
    <Suspense fallback={<PageSpinner />}>
      <OrderDetailPage />
    </Suspense>
  );
}
