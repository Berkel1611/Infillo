import type { Metadata } from "next";

import { NotificationsPage } from "@/features/notifications/components/NotificationsPage";

export const metadata: Metadata = { title: "Powiadomienia" };

export default function NotificationsRoute() {
  return <NotificationsPage />;
}
