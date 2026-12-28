"use client";

import { useRef } from "react";
import { toast } from "sonner";

import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import { Spinner } from "@/shared/ui/spinner";

import { usePayOrder } from "../hooks";
import type { Order } from "../types";

type OrderPaymentProps = {
  order: Order;
  /** The customer has just come back from the payment page. */
  returned: boolean;
  /** Still asking the server whether the payment arrived. */
  waiting: boolean;
};

/** The buyer's payment state of one order. The status changes only when the payment provider
 *  tells our server, so coming back from it proves nothing: we wait for the server. */
export function OrderPayment({ order, returned, waiting }: OrderPaymentProps) {
  const payOrder = usePayOrder();
  // A second click can arrive before React re-renders with `isPending`
  const busy = useRef(false);
  const unpaid = order.status === "awaiting_payment";

  function pay() {
    if (busy.current) {
      return;
    }
    busy.current = true;
    payOrder.mutate(order.id, {
      // The payment page is on another origin: a full navigation, not the router
      onSuccess: ({ url }) => window.location.assign(url),
      onError: (error) => toast.error(errorMessage(error)),
      onSettled: () => {
        busy.current = false;
      },
    });
  }

  let message: string | null = null;
  if (order.status === "cancelled") {
    message = "Zamówienie anulowano, bo nie zostało opłacone na czas.";
  } else if (unpaid && returned) {
    message = waiting
      ? "Czekamy na potwierdzenie płatności…"
      : "Potwierdzenie płatności jeszcze nie dotarło. Odśwież stronę za chwilę.";
  } else if (unpaid) {
    message = "Zamówienie czeka na płatność.";
  } else if (returned) {
    message = "Płatność potwierdzona.";
  }

  return (
    <div className="flex flex-col items-start gap-3">
      {/* Always in the page, so screen readers announce the text when it changes */}
      <p aria-live="polite" className="empty:hidden">
        {message}
      </p>
      {unpaid && !(returned && waiting) && (
        <Button onClick={pay} disabled={payOrder.isPending}>
          {payOrder.isPending && <Spinner data-icon="inline-start" />}
          Zapłać
        </Button>
      )}
    </div>
  );
}
