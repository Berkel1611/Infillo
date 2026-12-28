"use client";

import { CloudAlertIcon, PackageSearchIcon } from "@hugeicons/core-free-icons";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { useCurrentUser } from "@/features/auth/hooks";
import { formatPrice } from "@/features/catalog/availability";
import { positiveInt } from "@/features/catalog/urls";
import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";

import { formatDateTime } from "../format-date";
import { useOrder } from "../hooks";
import { OrderPayment } from "./OrderPayment";
import { OrderStatusBadge } from "./OrderStatusBadge";

// How long we keep asking after the customer returns from the payment page
const PAYMENT_WAIT_MS = 30_000;

const backToList = (
  <Button render={<Link href="/orders" />} nativeButton={false}>
    Wróć do zamówień
  </Button>
);

/** One order: the owner's view, and the administrator's view of any order. */
export function OrderDetailPage() {
  const { id } = useParams<{ id: string }>();
  const orderId = positiveInt(id);
  const { data: viewer } = useCurrentUser();
  const returned = useSearchParams().get("payment") === "success";
  const [gaveUp, setGaveUp] = useState(false);
  const waiting = returned && !gaveUp;
  const { data, error, isPending, isError, refetch } = useOrder(orderId, {
    waitForPayment: waiting,
  });

  useEffect(() => {
    if (!returned) {
      return;
    }
    const timer = setTimeout(() => setGaveUp(true), PAYMENT_WAIT_MS);
    return () => clearTimeout(timer);
  }, [returned]);

  // Someone else's order and a missing one both answer 404: the page says the same for both
  if (
    orderId === null ||
    (isError && error instanceof ApiError && error.code === "ORDER_NOT_FOUND")
  ) {
    return (
      <PageMessage
        icon={PackageSearchIcon}
        title="Nie znaleziono zamówienia"
        description="To zamówienie nie istnieje albo nie jest twoje."
        action={backToList}
      />
    );
  }
  if (isPending) {
    return <PageSpinner />;
  }
  // A failed poll keeps the order we already have: only a first load that failed ends here
  if (data === undefined) {
    return (
      <PageMessage
        icon={CloudAlertIcon}
        title="Nie udało się wczytać zamówienia"
        description={errorMessage(error)}
        action={<Button onClick={() => refetch()}>Spróbuj ponownie</Button>}
      />
    );
  }

  const order = data;
  const showCustomer = viewer?.role === "admin" && order.user !== null;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-8">
      <header className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold">Zamówienie nr {order.id}</h1>
        <div className="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
          <OrderStatusBadge status={order.status} />
          <span>Złożone {formatDateTime(order.created_at)}</span>
        </div>
      </header>

      {/* Only the buyer pays: an administrator just sees the status */}
      {viewer !== undefined && order.user?.id === viewer?.id && (
        <OrderPayment order={order} returned={returned} waiting={waiting} />
      )}

      <section aria-labelledby="items-heading" className="flex flex-col gap-3">
        <h2 id="items-heading" className="text-xl font-semibold">
          Pozycje
        </h2>
        <ul className="flex flex-col gap-2">
          {order.items.map((item) => (
            <li
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border bg-card p-4"
            >
              <span className="flex min-w-0 flex-col gap-1">
                {item.product_id !== null ? (
                  <Link
                    href={`/products/${item.product_id}`}
                    className="font-medium hover:underline"
                  >
                    {item.product_name}
                  </Link>
                ) : (
                  // The product was removed from the catalog; the order keeps its name
                  <span className="font-medium">{item.product_name}</span>
                )}
                <span className="text-sm text-muted-foreground">
                  {item.variant_label} · {item.quantity} ×{" "}
                  {formatPrice(item.unit_price)}
                </span>
                {item.made_to_order && (
                  <Badge variant="outline">Na zamówienie</Badge>
                )}
              </span>
              <span className="font-semibold">
                {formatPrice(item.line_total)}
              </span>
            </li>
          ))}
        </ul>
        <p className="flex justify-between border-t pt-3 text-lg font-semibold">
          <span>Razem</span>
          <span>{formatPrice(order.total)}</span>
        </p>
      </section>

      <section
        aria-labelledby="shipping-heading"
        className="flex flex-col gap-2"
      >
        <h2 id="shipping-heading" className="text-xl font-semibold">
          Wysyłka
        </h2>
        <address className="flex flex-col not-italic">
          <span>{order.recipient_name}</span>
          <span>{order.address.street}</span>
          <span>
            {order.address.postal_code} {order.address.city}
          </span>
          {order.address.phone && <span>Tel. {order.address.phone}</span>}
        </address>
        {showCustomer && (
          <p className="text-sm text-muted-foreground">
            Klient: {order.user?.username}
          </p>
        )}
      </section>

      <div>{backToList}</div>
    </div>
  );
}
