import type { Metadata } from "next";

import { OrdersPage } from "@/features/orders/components/OrdersPage";

export const metadata: Metadata = { title: "Moje zamówienia" };

export default function OrdersRoute() {
  return <OrdersPage />;
}
