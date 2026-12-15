import type { Availability } from "@/features/catalog/types";

/** What is wrong with a cart line (api/apps/orders/selectors.py). The order cannot be placed
 *  while any line has one. */
export type CartLineIssue = "UNAVAILABLE" | "INSUFFICIENT_STOCK";

/** One line of `GET /cart` (prices are text, as everywhere in the API). */
export type CartLine = {
  id: number;
  variant_id: number;
  product_id: number;
  product_name: string;
  variant: { color: string; material: string; size: string };
  unit_price: string;
  quantity: number;
  line_total: string;
  availability: Availability;
  /** Pieces left; set only together with the `INSUFFICIENT_STOCK` issue. */
  available: number | null;
  issue: CartLineIssue | null;
  thumbnail_url: string | null;
};

/** Every cart endpoint answers with the whole cart. */
export type Cart = {
  items: CartLine[];
  total: string;
  /** Pieces, not lines. */
  item_count: number;
};

/** The same limit as the API (apps.orders.models.MAX_LINE_QUANTITY). */
export const MAX_LINE_QUANTITY = 10;
