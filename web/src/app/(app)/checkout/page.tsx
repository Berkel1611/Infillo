import type { Metadata } from "next";

import { CheckoutPage } from "@/features/orders/components/CheckoutPage";

export const metadata: Metadata = { title: "Zamówienie" };

export default function CheckoutRoute() {
  return <CheckoutPage />;
}
