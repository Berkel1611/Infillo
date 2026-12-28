import { Badge } from "@/shared/ui/badge";

import { orderStatusLabels } from "../order-status";
import type { OrderStatus } from "../types";

const variants = {
  awaiting_payment: "outline",
  queued: "outline",
  printing: "secondary",
  shipped: "default",
  cancelled: "destructive",
} as const;

/** The status is always spelled out in words: color only reinforces it (W-OG-2). */
export function OrderStatusBadge({ status }: { status: OrderStatus }) {
  return <Badge variant={variants[status]}>{orderStatusLabels[status]}</Badge>;
}
