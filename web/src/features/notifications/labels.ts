import { formatPrice } from "@/features/catalog/availability";
import { orderStatusLabels } from "@/features/orders/order-status";
import type { OrderStatus } from "@/features/orders/types";

import type { Notification } from "./types";

type Description = { text: string; href: string };

// params come from the API as JSON: any of them may be missing or null, so every read is checked
function text(params: Notification["params"], key: string): string | null {
  const value = params[key];
  return typeof value === "string" && value.trim() !== "" ? value : null;
}

function productId(params: Notification["params"]): number | null {
  const value = params.product_id;
  return typeof value === "number" && Number.isInteger(value) ? value : null;
}

function orderId(params: Notification["params"]): number | null {
  const value = params.order_id;
  return typeof value === "number" && Number.isInteger(value) ? value : null;
}

// ` nr 7` after the word "zamówienie", or nothing when the snapshot has no id
function orderNumber(params: Notification["params"]): string {
  const id = orderId(params);
  return id === null ? "" : ` nr ${id}`;
}

function productPart(params: Notification["params"]): string {
  const name = text(params, "product_name");
  return name === null ? "produktu" : `produktu „${name}”`;
}

function commentHref(params: Notification["params"]): string {
  const id = productId(params);
  return id === null ? "/products" : `/products/${id}#comments`;
}

// ` „Name”` after the word "produkt", or nothing when the snapshot has no name
function quotedName(params: Notification["params"]): string {
  const name = text(params, "product_name");
  return name === null ? "" : ` „${name}”`;
}

// A product page for managers (any status) or the public one; the list when the id is missing
function manageHref(params: Notification["params"]): string {
  const id = productId(params);
  return id === null ? "/manage/products" : `/manage/products/${id}`;
}

/** The sentence and the target of a notification. The API sends codes, so the Polish wording
 *  lives here; unknown codes (a newer API) still get a harmless default. */
export function describeNotification(n: Notification): Description {
  const { params } = n;
  const actor = text(params, "actor_username");

  switch (n.kind) {
    case "COMMENT_SUBMITTED":
      return {
        text: `${actor === null ? "Nowy komentarz" : `Komentarz użytkownika ${actor}`} do ${productPart(params)} czeka na zatwierdzenie.`,
        href: "/manage/comments",
      };
    case "COMMENT_APPROVED":
      return {
        text: `Twój komentarz do ${productPart(params)} został zatwierdzony.`,
        href: commentHref(params),
      };
    case "COMMENT_REJECTED": {
      const reason = text(params, "reason");
      return {
        text: `Twój komentarz do ${productPart(params)} został odrzucony.${reason === null ? "" : ` Powód: ${reason}`}`,
        href: commentHref(params),
      };
    }
    case "COMMENT_REPLY":
      return {
        text: `${actor === null ? "Ktoś" : `Użytkownik ${actor}`} odpowiedział na Twój komentarz do ${productPart(params)}.`,
        href: commentHref(params),
      };
    case "CATEGORY_ASSIGNED": {
      const name = text(params, "category_name");
      return {
        text:
          name === null
            ? "Przydzielono Ci nową kategorię."
            : `Przydzielono Ci kategorię „${name}”.`,
        href: "/manage/products",
      };
    }
    case "PRODUCT_SUBMITTED":
      return {
        text: `Produkt${quotedName(params)} czeka na akceptację.${actor === null ? "" : ` Zgłosił: ${actor}.`}`,
        href: "/manage/products/pending",
      };
    case "PRODUCT_UNPUBLISHED":
      return {
        text: `${actor === null ? "Moderator" : `Moderator ${actor}`} zdjął z publikacji produkt${quotedName(params)}.`,
        href: manageHref(params),
      };
    case "PRODUCT_APPROVED": {
      const id = productId(params);
      return {
        text: `Twój produkt${quotedName(params)} został opublikowany.`,
        href: id === null ? "/products" : `/products/${id}`,
      };
    }
    case "PRODUCT_REJECTED": {
      const reason = text(params, "reason");
      return {
        text: `Twój produkt${quotedName(params)} został odrzucony.${reason === null ? "" : ` Powód: ${reason}`}`,
        href: manageHref(params),
      };
    }
    case "ORDER_PLACED": {
      const total = text(params, "total");
      const customer = text(params, "customer_username");
      return {
        text: `Nowe zamówienie${orderNumber(params)}${total === null ? "" : ` na kwotę ${formatPrice(total)}`}${customer === null ? "" : ` od ${customer}`}.`,
        href: "/admin/orders",
      };
    }
    case "ORDER_STATUS_CHANGED": {
      const status = text(params, "status");
      const label =
        status !== null && status in orderStatusLabels
          ? orderStatusLabels[status as OrderStatus]
          : null;
      const id = orderId(params);
      return {
        text: `Zamówienie${orderNumber(params)}${label === null ? " zmieniło status" : ` ma teraz status: ${label}`}.`,
        href: id === null ? "/orders" : `/orders/${id}`,
      };
    }
    case "ROLE_CHANGED": {
      const role = text(params, "role");
      const suffix =
        role === "moderator"
          ? " na moderatora"
          : role === "user"
            ? " na użytkownika"
            : "";
      return {
        text: `Twoja rola została zmieniona${suffix}.`,
        href: "/account",
      };
    }
    default:
      return { text: "Masz nowe powiadomienie.", href: "/notifications" };
  }
}
