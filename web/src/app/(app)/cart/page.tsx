import type { Metadata } from "next";

import { CartPage } from "@/features/cart/components/CartPage";

export const metadata: Metadata = { title: "Koszyk" };

export default function CartRoute() {
  return <CartPage />;
}
