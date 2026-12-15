import type { OrderStatus } from "./types";

/** Polish names of the order statuses. A status is always shown as a word, never by color
 *  alone (W-OG-2). */
export const orderStatusLabels: Record<OrderStatus, string> = {
  queued: "W kolejce do druku",
  printing: "Drukowanie",
  shipped: "Wysłane",
};
