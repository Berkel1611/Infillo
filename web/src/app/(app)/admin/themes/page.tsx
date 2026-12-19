import type { Metadata } from "next";

import { RoleGate } from "@/features/auth/components/RoleGate";
import { ThemesAdminPage } from "@/features/themes-admin/components/ThemesAdminPage";

export const metadata: Metadata = { title: "Motywy" };

export default function AdminThemesPage() {
  return (
    <RoleGate roles={["admin"]}>
      <ThemesAdminPage />
    </RoleGate>
  );
}
