import type { Metadata } from "next";

import { RoleGate } from "@/features/auth/components/RoleGate";
import { PendingProductsPage } from "@/features/moderation/components/PendingProductsPage";

export const metadata: Metadata = { title: "Produkty do akceptacji" };

// Only administrators decide on products; the API refuses everybody else as well
export default function ManagePendingProductsPage() {
  return (
    <RoleGate roles={["admin"]}>
      <PendingProductsPage />
    </RoleGate>
  );
}
