"use client";

import { useRef, useState } from "react";
import { toast } from "sonner";

import { useCurrentUser } from "@/features/auth/hooks";
import {
  usePublishProduct,
  useSubmitProduct,
  useUnpublishProduct,
} from "@/features/catalog/hooks";
import { productStatusLabels } from "@/features/catalog/product-status";
import type { ProductDetail, ProductStatus } from "@/features/catalog/types";
import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import { Spinner } from "@/shared/ui/spinner";

import { RejectProductDialog } from "./RejectProductDialog";

// The status is always a word (productStatusLabels): colour is never the only carrier of
// information (W-OG-2)
const statusHints: Record<ProductStatus, string> = {
  draft: "Szkic widzą tylko osoby, które zarządzają kategorią produktu.",
  pending:
    "Administrator zdecyduje, czy produkt trafi do sklepu. Do tego czasu nie widzą go klienci.",
  published:
    "Produkt widzą wszyscy. Zmiany zapisane w formularzu działają od razu.",
};

/** The status of an existing product and the buttons that change it. Moderators submit a draft
 *  and take a published product down; administrators publish, reject and take down. The server
 *  checks every one of these again, so hiding a button here is only a convenience. */
export function ProductStatusPanel({ product }: { product: ProductDetail }) {
  const { data: user } = useCurrentUser();
  const heading = useRef<HTMLHeadingElement>(null);
  const rejectOpener = useRef<HTMLElement | null>(null);
  const [rejecting, setRejecting] = useState(false);
  const submit = useSubmitProduct();
  const publish = usePublishProduct();
  const unpublish = useUnpublishProduct();

  const role = user?.role;
  if (role !== "moderator" && role !== "admin") {
    return null;
  }
  const isAdmin = role === "admin";
  const { status } = product;
  const busy = submit.isPending || publish.isPending || unpublish.isPending;

  // The button that was pressed often disappears (the status changed). Without this the focus
  // would fall to <body>; after an error the button stays and so does the focus.
  function focusHeadingIfGone(button: HTMLElement) {
    if (!button.isConnected) {
      heading.current?.focus();
    }
  }

  // `start` calls the mutation of the pressed button with the given callbacks
  function change(
    start: (callbacks: {
      onSuccess: () => void;
      onError: (error: unknown) => void;
      onSettled: () => void;
    }) => void,
    success: string,
    button: HTMLElement,
  ) {
    start({
      onSuccess: () => toast.success(success),
      onError: (error) => toast.error(errorMessage(error)),
      // After the hook's onSettled (the product was refetched), so the button is really gone
      onSettled: () => requestAnimationFrame(() => focusHeadingIfGone(button)),
    });
  }

  const canSubmit = !isAdmin && status === "draft";
  const canPublish = isAdmin && status !== "published";
  const canReject = isAdmin && status === "pending";
  const canUnpublish = status === "published";

  return (
    <section
      aria-labelledby="product-status-heading"
      className="flex flex-col gap-3 rounded-2xl border bg-card p-4"
    >
      <h2
        id="product-status-heading"
        ref={heading}
        tabIndex={-1}
        className="text-base font-medium outline-none"
      >
        Status: {productStatusLabels[status]}
      </h2>
      <p className="text-sm text-muted-foreground">{statusHints[status]}</p>

      {status === "draft" && product.rejection_reason !== "" && (
        <p className="text-sm">
          Ostatnie zgłoszenie zostało odrzucone. Powód:{" "}
          <span className="[overflow-wrap:anywhere] break-words">
            {product.rejection_reason}
          </span>
        </p>
      )}

      {!isAdmin && status === "pending" && (
        <p className="text-sm text-muted-foreground">
          Możesz nadal poprawiać produkt, zanim administrator zdecyduje.
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        {canSubmit && (
          <Button
            type="button"
            disabled={busy}
            onClick={(event) =>
              change(
                (callbacks) => submit.mutate(product.id, callbacks),
                "Produkt zgłoszony do akceptacji.",
                event.currentTarget,
              )
            }
          >
            {submit.isPending && <Spinner data-icon="inline-start" />}
            Zgłoś do akceptacji
          </Button>
        )}
        {canPublish && (
          <Button
            type="button"
            disabled={busy}
            onClick={(event) =>
              change(
                // the status shown in this panel: a 409 if it changed in the meantime
                (callbacks) =>
                  publish.mutate(
                    { id: product.id, expectedStatus: status },
                    callbacks,
                  ),
                "Produkt opublikowany.",
                event.currentTarget,
              )
            }
          >
            {publish.isPending && <Spinner data-icon="inline-start" />}
            Opublikuj
          </Button>
        )}
        {canReject && (
          <Button
            type="button"
            variant="outline"
            disabled={busy}
            onClick={(event) => {
              rejectOpener.current = event.currentTarget;
              setRejecting(true);
            }}
          >
            Odrzuć…
          </Button>
        )}
        {canUnpublish && (
          <Button
            type="button"
            variant="outline"
            disabled={busy}
            onClick={(event) =>
              change(
                (callbacks) => unpublish.mutate(product.id, callbacks),
                "Produkt zdjęty z publikacji.",
                event.currentTarget,
              )
            }
          >
            {unpublish.isPending && <Spinner data-icon="inline-start" />}
            Zdejmij z publikacji
          </Button>
        )}
      </div>

      {(canSubmit || canPublish || canUnpublish) && (
        <p className="text-sm text-muted-foreground">
          Zmiana statusu dotyczy zapisanej wersji produktu. Najpierw zapisz
          zmiany w formularzu.
        </p>
      )}

      <RejectProductDialog
        product={rejecting ? { id: product.id, name: product.name } : null}
        returnFocusTo={rejectOpener}
        onClose={() => {
          setRejecting(false);
          // After a 409 the product was refetched under the open dialog and the "Odrzuć…"
          // button may be gone: finalFocus has nothing to return to
          const opener = rejectOpener.current;
          if (opener) {
            requestAnimationFrame(() => focusHeadingIfGone(opener));
          }
        }}
        onRejected={() => {
          setRejecting(false);
          heading.current?.focus();
        }}
      />
    </section>
  );
}
