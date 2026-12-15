"use client";

import {
  CloudAlertIcon,
  Delete02Icon,
  Package01Icon,
  ShoppingBasket01Icon,
} from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import Image from "next/image";
import Link from "next/link";
import { useRef } from "react";
import { toast } from "sonner";

import { formatPrice, variantLabel } from "@/features/catalog/availability";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import { Button } from "@/shared/ui/button";

import { useCart, useRemoveItem, useSetQuantity } from "../hooks";
import { type CartLine, MAX_LINE_QUANTITY } from "../types";

const QUANTITIES = Array.from({ length: MAX_LINE_QUANTITY }, (_, i) => i + 1);

/** What is wrong with a line, in words (never by color alone, W-OG-2). */
function issueText(line: CartLine): string | null {
  if (line.issue === "UNAVAILABLE") {
    return "Ten wariant nie jest już dostępny. Usuń go z koszyka, aby złożyć zamówienie.";
  }
  if (line.issue === "INSUFFICIENT_STOCK") {
    return `W magazynie jest tylko ${line.available ?? 0} szt. Zmniejsz ilość, aby złożyć zamówienie.`;
  }
  return null;
}

export function CartPage() {
  const { data: cart, isPending, isError, refetch } = useCart();
  const setQuantity = useSetQuantity();
  const removeItem = useRemoveItem();
  const headingRef = useRef<HTMLHeadingElement>(null);

  if (isPending) {
    return <PageSpinner />;
  }
  if (isError) {
    return (
      <PageMessage
        icon={CloudAlertIcon}
        title="Nie udało się wczytać koszyka"
        description="Sprawdź połączenie i spróbuj ponownie."
        action={<Button onClick={() => refetch()}>Spróbuj ponownie</Button>}
      />
    );
  }
  if (cart.items.length === 0) {
    return (
      <PageMessage
        icon={ShoppingBasket01Icon}
        title="Twój koszyk jest pusty"
        description="Dodaj do niego produkty, aby złożyć zamówienie."
        action={
          <Button render={<Link href="/products" />} nativeButton={false}>
            Przeglądaj produkty
          </Button>
        }
      />
    );
  }

  const blocked = cart.items.some((line) => line.issue !== null);
  const busy = setQuantity.isPending || removeItem.isPending;

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6 px-4 py-8">
      {/* tabIndex -1: after a line is removed the focus moves here instead of being lost */}
      <h1
        ref={headingRef}
        tabIndex={-1}
        className="text-3xl font-semibold outline-none"
      >
        Koszyk
      </h1>

      <ul className="flex flex-col gap-3">
        {cart.items.map((line) => {
          const issue = issueText(line);
          const name = `${line.product_name}, ${variantLabel(line.variant)}`;
          return (
            <li
              key={line.id}
              className="flex flex-col gap-3 rounded-2xl border bg-card p-4 sm:flex-row sm:items-center"
            >
              <div
                aria-hidden
                className="relative grid size-20 shrink-0 place-items-center overflow-hidden rounded-xl bg-muted text-muted-foreground"
              >
                {line.thumbnail_url ? (
                  <Image
                    src={line.thumbnail_url}
                    alt=""
                    fill
                    sizes="80px"
                    unoptimized // the backend already made the thumbnail
                    className="object-contain"
                  />
                ) : (
                  <HugeiconsIcon icon={Package01Icon} className="size-8" />
                )}
              </div>

              <div className="flex min-w-0 flex-1 flex-col gap-1">
                <Link
                  href={`/products/${line.product_id}`}
                  className="truncate font-medium hover:underline"
                >
                  {line.product_name}
                </Link>
                <span className="text-sm text-muted-foreground">
                  {variantLabel(line.variant)} · {formatPrice(line.unit_price)}
                </span>
                {issue && (
                  <p role="alert" className="text-sm text-destructive">
                    {issue}
                  </p>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <label className="flex items-center gap-2 text-sm">
                  <span>Ilość</span>
                  <select
                    value={line.quantity}
                    disabled={busy}
                    aria-label={`Ilość: ${name}`}
                    onChange={(event) =>
                      setQuantity.mutate(
                        {
                          itemId: line.id,
                          quantity: Number(event.target.value),
                        },
                        {
                          onError: (error) => toast.error(errorMessage(error)),
                        },
                      )
                    }
                    className="h-9 rounded-4xl border border-input bg-input/30 px-3 text-base outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 md:text-sm"
                  >
                    {QUANTITIES.map((n) => (
                      <option key={n} value={n}>
                        {n}
                      </option>
                    ))}
                  </select>
                </label>
                <span className="w-24 text-right font-semibold">
                  {formatPrice(line.line_total)}
                </span>
                <Button
                  variant="ghost"
                  size="icon"
                  disabled={busy}
                  aria-label={`Usuń z koszyka: ${name}`}
                  onClick={() =>
                    removeItem.mutate(line.id, {
                      onSuccess: () => headingRef.current?.focus(),
                      onError: (error) => toast.error(errorMessage(error)),
                    })
                  }
                >
                  <HugeiconsIcon icon={Delete02Icon} aria-hidden />
                </Button>
              </div>
            </li>
          );
        })}
      </ul>

      <section
        aria-label="Podsumowanie"
        className="flex flex-col gap-4 rounded-2xl border bg-card p-5 sm:flex-row sm:items-center sm:justify-between"
      >
        <div className="flex flex-col">
          <span className="text-sm text-muted-foreground">
            Razem ({cart.item_count} szt.)
          </span>
          <span className="text-3xl font-semibold">
            {formatPrice(cart.total)}
          </span>
        </div>
        <div className="flex flex-col gap-2 sm:items-end">
          <Button
            disabled={blocked || busy}
            render={blocked ? undefined : <Link href="/checkout" />}
            nativeButton={blocked}
          >
            Przejdź do zamówienia
          </Button>
          {blocked && (
            <p className="text-sm text-muted-foreground">
              Popraw zaznaczone pozycje, aby złożyć zamówienie.
            </p>
          )}
        </div>
      </section>
    </div>
  );
}
