export type OrderStatus =
  "awaiting_payment" | "queued" | "printing" | "shipped" | "cancelled";

/** A line of `GET /orders` (the customer's list). */
export type OrderRow = {
  id: number;
  status: OrderStatus;
  total: string;
  /** Pieces, not lines. */
  item_count: number;
  created_at: string;
};

export type OrderUser = { id: number; username: string };

/** A line of `GET /orders/all` (the administrator's list). */
export type AdminOrderRow = OrderRow & {
  recipient_name: string;
  user: OrderUser | null;
};

/** A snapshot of a variant at the moment of ordering: later changes in the catalog do not
 *  touch it, and the links are `null` once the product or variant is gone. */
export type OrderItem = {
  id: number;
  product_id: number | null;
  variant_id: number | null;
  product_name: string;
  variant_label: string;
  unit_price: string;
  quantity: number;
  line_total: string;
  made_to_order: boolean;
};

export type OrderAddress = {
  street: string;
  postal_code: string;
  city: string;
  phone: string;
};

/** `GET /orders/{id}` and every answer that changes an order. */
export type Order = {
  id: number;
  status: OrderStatus;
  total: string;
  created_at: string;
  recipient_name: string;
  address: OrderAddress;
  user: OrderUser | null;
  items: OrderItem[];
};

/** Body of `POST /orders`. Without `address` the profile address is used. */
export type PlaceOrderInput = {
  address?:
    | (Omit<OrderAddress, "phone"> & {
        phone?: string;
        /** Save this address in the profile too. */
        remember?: boolean;
      })
    | null;
  /** The total the customer saw: a different current total refuses the order (409). */
  expected_total?: string | null;
};

export type AdminOrdersQuery = { status: OrderStatus | null; page: number };
