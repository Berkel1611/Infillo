import { Badge } from "@/shared/ui/badge";

import { productStatusLabels } from "../product-status";
import type { ProductStatus } from "../types";

const variants = {
  draft: "outline",
  pending: "secondary",
  published: "default",
} as const;

/** The status is always spelled out in words: color only reinforces it (W-OG-2). */
export function ProductStatusBadge({ status }: { status: ProductStatus }) {
  return (
    <Badge variant={variants[status]}>{productStatusLabels[status]}</Badge>
  );
}
