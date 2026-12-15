"use client";

import Link from "next/link";
import { useId, useRef, useState } from "react";
import { toast } from "sonner";

import { useCurrentUser } from "@/features/auth/hooks";
import type { Variant } from "@/features/catalog/types";
import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import { Label } from "@/shared/ui/label";

import { useAddToCart } from "../hooks";
import { MAX_LINE_QUANTITY } from "../types";

const QUANTITIES = Array.from({ length: MAX_LINE_QUANTITY }, (_, i) => i + 1);

type AddToCartProps = {
  /** The chosen variant; undefined until every group has a choice. */
  variant: Variant | undefined;
  /** Where to come back to after logging in. */
  returnTo: string;
};

/** The "add to cart" part of the variant panel. A guest is sent to log in; a variant that
 *  cannot be bought (sold out) or is not chosen yet leaves the button disabled. */
export function AddToCart({ variant, returnTo }: AddToCartProps) {
  const { data: user, isPending: userPending } = useCurrentUser();
  const add = useAddToCart();
  const [quantity, setQuantity] = useState(1);
  const quantityId = useId();
  // A second click can arrive before React re-renders with `isPending`; the ref closes
  // that gap, so one double-click never adds twice
  const busy = useRef(false);

  if (userPending) {
    return null;
  }
  if (!user) {
    return (
      <Button
        variant="outline"
        render={<Link href={`/login?next=${encodeURIComponent(returnTo)}`} />}
        nativeButton={false}
      >
        Zaloguj się, aby kupić
      </Button>
    );
  }

  const soldOut = variant?.availability === "OUT_OF_STOCK";

  function submit() {
    if (!variant || busy.current) {
      return;
    }
    busy.current = true;
    add.mutate(
      { variantId: variant.id, quantity },
      {
        // sonner's toaster is a live region, so a screen reader announces the result
        onSuccess: () => toast.success("Dodano do koszyka."),
        onError: (error) => toast.error(errorMessage(error)),
        onSettled: () => {
          busy.current = false;
        },
      },
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-2">
        <Label htmlFor={quantityId}>Ilość</Label>
        <select
          id={quantityId}
          value={quantity}
          onChange={(event) => setQuantity(Number(event.target.value))}
          className="h-9 w-full rounded-4xl border border-input bg-input/30 px-3 text-base outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 md:text-sm"
        >
          {QUANTITIES.map((n) => (
            <option key={n} value={n}>
              {n}
            </option>
          ))}
        </select>
      </div>
      <Button
        onClick={submit}
        disabled={!variant || soldOut || add.isPending}
        aria-describedby={!variant || soldOut ? hintId(quantityId) : undefined}
      >
        {add.isPending ? "Dodawanie…" : "Dodaj do koszyka"}
      </Button>
      {(!variant || soldOut) && (
        <p id={hintId(quantityId)} className="text-sm text-muted-foreground">
          {soldOut
            ? "Ten wariant jest wyprzedany."
            : "Wybierz wariant, aby dodać go do koszyka."}
        </p>
      )}
    </div>
  );
}

function hintId(base: string): string {
  return `${base}-hint`;
}
