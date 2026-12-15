"use client";

import { ShoppingBasket01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import Link from "next/link";

import { useCurrentUser } from "@/features/auth/hooks";
import { Button } from "@/shared/ui/button";

import { useCart } from "../hooks";

/** The cart icon in the header: nothing for a guest, so no request is sent without a session. */
export function CartLink() {
  const { data: user } = useCurrentUser();
  return user ? <CartIcon /> : null;
}

function CartIcon() {
  const { data } = useCart();
  const count = data?.item_count ?? 0;

  return (
    <Button
      variant="ghost"
      size="icon"
      className="relative"
      render={<Link href="/cart" />}
      nativeButton={false}
      aria-label={`Koszyk, sztuk: ${count}`}
    >
      <HugeiconsIcon icon={ShoppingBasket01Icon} aria-hidden />
      {count > 0 && (
        // The label already says the number, so the visible badge is hidden from readers
        <span
          aria-hidden
          className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-[10px] leading-none font-semibold text-primary-foreground"
        >
          {count > 9 ? "9+" : count}
        </span>
      )}
    </Button>
  );
}
