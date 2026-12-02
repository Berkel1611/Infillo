import type { ProductStatus } from "./types";

/** Polish names of the product statuses: one list for the badge and the status panel. */
export const productStatusLabels: Record<ProductStatus, string> = {
  draft: "Szkic",
  pending: "Oczekuje na akceptację",
  published: "Opublikowany",
};
