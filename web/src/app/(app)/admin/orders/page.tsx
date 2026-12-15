import type { Metadata } from "next";

import { RoleGate } from "@/features/auth/components/RoleGate";
import { AdminOrdersPage } from "@/features/orders/components/AdminOrdersPage";

export const metadata: Metadata = { title: "Zamówienia klientów" };

export default function AdminOrdersRoute() {
  return (
    <RoleGate roles={["admin"]}>
      <AdminOrdersPage />
    </RoleGate>
  );
}
