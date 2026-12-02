import type { Metadata } from "next";

import { RoleGate } from "@/features/auth/components/RoleGate";
import { PendingCommentsPage } from "@/features/moderation/components/PendingCommentsPage";

export const metadata: Metadata = { title: "Komentarze do akceptacji" };

export default function ManageCommentsPage() {
  return (
    <RoleGate roles={["moderator", "admin"]}>
      <PendingCommentsPage />
    </RoleGate>
  );
}
