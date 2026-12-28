"use client";

import { CloudAlertIcon, Invoice01Icon } from "@hugeicons/core-free-icons";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { formatPrice } from "@/features/catalog/availability";
import { PAGE_SIZE } from "@/features/catalog/types";
import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import { Button } from "@/shared/ui/button";
import { PageNav } from "@/shared/ui/page-nav";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/shared/ui/table";

import { formatDateTime } from "../format-date";
import { useAllOrders, usePrintOrder, useShipOrder } from "../hooks";
import { orderStatusLabels } from "../order-status";
import type { AdminOrdersQuery, OrderStatus } from "../types";
import { OrderStatusBadge } from "./OrderStatusBadge";

const STATUSES = Object.keys(orderStatusLabels) as OrderStatus[];

/** The administrator's list of every order, with the two steps of their part of the flow:
 *  queued -> printing -> shipped. Payment and cancelling happen on their own. */
export function AdminOrdersPage() {
  const [query, setQuery] = useState<AdminOrdersQuery>({
    status: null,
    page: 1,
  });
  const { data, error, isPending, isError, isPlaceholderData, refetch } =
    useAllOrders(query);
  const printOrder = usePrintOrder();
  const shipOrder = useShipOrder();
  const heading = useRef<HTMLHeadingElement>(null);
  const busy = printOrder.isPending || shipOrder.isPending;

  // Advancing the last order of a later page (or of a filtered list) removes that page: the
  // API answers 404 for a page that does not exist, so we offer a way back, not a dead error
  const pageGone =
    isError &&
    query.page > 1 &&
    error instanceof ApiError &&
    error.status === 404;

  function advance(id: number, status: OrderStatus) {
    const mutation = status === "queued" ? printOrder : shipOrder;
    mutation.mutate(id, {
      onSuccess: () => {
        toast.success(
          status === "queued"
            ? `Zamówienie nr ${id}: rozpoczęto druk.`
            : `Zamówienie nr ${id}: oznaczono jako wysłane.`,
        );
        // With a filter on, the row leaves the list and takes the focus with it
        heading.current?.focus();
      },
      onError: (error) => toast.error(errorMessage(error)),
    });
  }

  const totalPages = data ? Math.max(1, Math.ceil(data.count / PAGE_SIZE)) : 1;

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-8">
      <h1
        ref={heading}
        tabIndex={-1}
        className="text-3xl font-semibold outline-none"
      >
        Zamówienia klientów
      </h1>

      <div
        role="group"
        aria-label="Filtr statusu"
        className="flex flex-wrap gap-2"
      >
        <Button
          variant={query.status === null ? "default" : "outline"}
          aria-pressed={query.status === null}
          onClick={() => setQuery({ status: null, page: 1 })}
        >
          Wszystkie
        </Button>
        {STATUSES.map((status) => (
          <Button
            key={status}
            variant={query.status === status ? "default" : "outline"}
            aria-pressed={query.status === status}
            onClick={() => setQuery({ status, page: 1 })}
          >
            {orderStatusLabels[status]}
          </Button>
        ))}
      </div>

      {isPending ? (
        <PageSpinner />
      ) : pageGone ? (
        <PageMessage
          icon={Invoice01Icon}
          title="Ta strona już nie istnieje"
          description="Lista zamówień się zmieniła."
          action={
            <Button onClick={() => setQuery((q) => ({ ...q, page: 1 }))}>
              Przejdź do pierwszej strony
            </Button>
          }
          heading="h2"
        />
      ) : isError ? (
        <PageMessage
          icon={CloudAlertIcon}
          title="Nie udało się wczytać zamówień"
          description="Sprawdź połączenie i spróbuj ponownie."
          action={<Button onClick={() => refetch()}>Spróbuj ponownie</Button>}
          heading="h2"
        />
      ) : data.count === 0 ? (
        <PageMessage
          icon={Invoice01Icon}
          title="Brak zamówień"
          description={
            query.status === null
              ? "Nikt jeszcze nie złożył zamówienia."
              : "Żadne zamówienie nie ma tego statusu."
          }
          heading="h2"
        />
      ) : (
        <>
          <div aria-busy={isPlaceholderData} className="aria-busy:opacity-60">
            <Table>
              <TableCaption className="sr-only">
                Zamówienia klientów
              </TableCaption>
              <TableHeader>
                <TableRow>
                  <TableHead>Numer</TableHead>
                  <TableHead>Złożone</TableHead>
                  <TableHead>Klient</TableHead>
                  <TableHead>Odbiorca</TableHead>
                  <TableHead>Sztuk</TableHead>
                  <TableHead>Kwota</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Akcje</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.results.map((order) => (
                  <TableRow key={order.id}>
                    <TableCell className="font-medium">
                      <Link
                        href={`/orders/${order.id}`}
                        className="underline-offset-4 hover:underline"
                      >
                        Nr {order.id}
                      </Link>
                    </TableCell>
                    <TableCell>{formatDateTime(order.created_at)}</TableCell>
                    <TableCell>
                      {/* null: the customer deleted the account, the order stays */}
                      {order.user?.username ?? "Konto usunięte"}
                    </TableCell>
                    <TableCell>{order.recipient_name}</TableCell>
                    <TableCell>{order.item_count}</TableCell>
                    <TableCell>{formatPrice(order.total)}</TableCell>
                    <TableCell>
                      <OrderStatusBadge status={order.status} />
                    </TableCell>
                    <TableCell>
                      {order.status !== "queued" &&
                      order.status !== "printing" ? (
                        <span className="text-muted-foreground">
                          <span aria-hidden>—</span>
                          <span className="sr-only">Brak dostępnych akcji</span>
                        </span>
                      ) : (
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={busy}
                          aria-label={`${
                            order.status === "queued"
                              ? "Rozpocznij druk"
                              : "Oznacz jako wysłane"
                          }: zamówienie nr ${order.id}`}
                          onClick={() => advance(order.id, order.status)}
                        >
                          {order.status === "queued"
                            ? "Rozpocznij druk"
                            : "Oznacz jako wysłane"}
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>

          <PageNav
            page={query.page}
            totalPages={totalPages}
            hasPrevious={data.previous !== null}
            hasNext={data.next !== null}
            onPageChange={(page) => setQuery((q) => ({ ...q, page }))}
          />
        </>
      )}
    </div>
  );
}
