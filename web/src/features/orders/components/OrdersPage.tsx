"use client";

import { CloudAlertIcon, Invoice01Icon } from "@hugeicons/core-free-icons";
import Link from "next/link";
import { useState } from "react";

import { PAGE_SIZE } from "@/features/catalog/types";
import { formatPrice } from "@/features/catalog/availability";
import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import { Button } from "@/shared/ui/button";
import { PageNav } from "@/shared/ui/page-nav";

import { formatDateTime } from "../format-date";
import { useOrders } from "../hooks";
import { OrderStatusBadge } from "./OrderStatusBadge";

/** The signed-in user's own orders, the newest first. */
export function OrdersPage() {
  const [page, setPage] = useState(1);
  const { data, error, isPending, isError, isPlaceholderData, refetch } =
    useOrders(page);

  if (isPending) {
    return <PageSpinner />;
  }
  // The API answers 404 for a page that no longer exists: offer a way back, not a dead error
  if (
    isError &&
    page > 1 &&
    error instanceof ApiError &&
    error.status === 404
  ) {
    return (
      <PageMessage
        icon={Invoice01Icon}
        title="Ta strona już nie istnieje"
        description="Lista zamówień się zmieniła."
        action={
          <Button onClick={() => setPage(1)}>
            Przejdź do pierwszej strony
          </Button>
        }
      />
    );
  }
  if (isError) {
    return (
      <PageMessage
        icon={CloudAlertIcon}
        title="Nie udało się wczytać zamówień"
        description={errorMessage(error)}
        action={<Button onClick={() => refetch()}>Spróbuj ponownie</Button>}
      />
    );
  }
  if (data.count === 0) {
    return (
      <PageMessage
        icon={Invoice01Icon}
        title="Nie masz jeszcze zamówień"
        description="Gdy złożysz zamówienie, zobaczysz je tutaj razem ze statusem."
        action={
          <Button render={<Link href="/products" />} nativeButton={false}>
            Przeglądaj produkty
          </Button>
        }
      />
    );
  }

  const totalPages = Math.max(1, Math.ceil(data.count / PAGE_SIZE));

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-8">
      <h1 className="text-3xl font-semibold">Moje zamówienia</h1>

      <ul
        aria-busy={isPlaceholderData}
        className="flex flex-col gap-3 aria-busy:opacity-60"
      >
        {data.results.map((order) => (
          <li key={order.id}>
            <Link
              href={`/orders/${order.id}`}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border bg-card p-4 hover:bg-muted/50"
            >
              <span className="flex flex-col gap-1">
                <span className="font-medium">Zamówienie nr {order.id}</span>
                <span className="text-sm text-muted-foreground">
                  {formatDateTime(order.created_at)} · {order.item_count} szt.
                </span>
              </span>
              <span className="flex items-center gap-4">
                <OrderStatusBadge status={order.status} />
                <span className="font-semibold">
                  {formatPrice(order.total)}
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>

      <PageNav
        page={page}
        totalPages={totalPages}
        hasPrevious={data.previous !== null}
        hasNext={data.next !== null}
        onPageChange={setPage}
      />
    </div>
  );
}
