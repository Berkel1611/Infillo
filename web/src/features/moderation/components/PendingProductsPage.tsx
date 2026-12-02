"use client";

import { CloudAlertIcon } from "@hugeicons/core-free-icons";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { formatPrice } from "@/features/catalog/availability";
import { AvailabilityBadge } from "@/features/catalog/components/AvailabilityBadge";
import {
  usePendingProducts,
  usePublishProduct,
} from "@/features/catalog/hooks";
import { type PendingProduct, PAGE_SIZE } from "@/features/catalog/types";
import { RejectProductDialog } from "@/features/manage-products/components/RejectProductDialog";
import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import { cn } from "@/shared/lib/utils";
import { Button } from "@/shared/ui/button";
import { PageNav } from "@/shared/ui/page-nav";
import { Spinner } from "@/shared/ui/spinner";

const dateFormat = new Intl.DateTimeFormat("pl-PL", {
  dateStyle: "medium",
  timeStyle: "short",
});

/** The admin's queue: products that moderators submitted, the oldest submission first. Same
 *  shape as the queue of comments (PendingCommentsPage). */
export function PendingProductsPage() {
  const heading = useRef<HTMLHeadingElement>(null);
  const rejectOpener = useRef<HTMLElement | null>(null);
  const [page, setPage] = useState(1);
  const [rejecting, setRejecting] = useState<PendingProduct | null>(null);
  const { data, error, isPending, isError, isPlaceholderData, refetch } =
    usePendingProducts(page);
  const publish = usePublishProduct();

  // The last product of a page can leave the queue (a decision, or another admin was faster):
  // the API answers 404 for a page that no longer exists
  const pageGone =
    isError && page > 1 && error instanceof ApiError && error.status === 404;
  const totalPages = data ? Math.max(1, Math.ceil(data.count / PAGE_SIZE)) : 1;

  // The row with the button that was pressed disappears after a decision. Without this the
  // focus would fall to <body> and a keyboard user would have to tab from the top again
  function focusHeading() {
    heading.current?.focus();
  }

  // Only when the button is really gone: after a network error the row stays and so does the focus
  function focusHeadingIfGone(button: HTMLElement) {
    if (!button.isConnected) {
      focusHeading();
    }
  }

  function publishProduct(product: PendingProduct, button: HTMLElement) {
    // "pending" is what this list shows: if another admin decided first, the API answers 409
    publish.mutate(
      { id: product.id, expectedStatus: "pending" },
      {
        onSuccess: () => toast.success("Produkt opublikowany."),
        // The list is refreshed anyway (see useRefreshAfterStatusChange): for
        // PRODUCT_ALREADY_PUBLISHED the product simply disappears and the message says why
        onError: (err) => toast.error(errorMessage(err)),
        // Runs after the hook's own onSettled, i.e. after the lists were refetched: only now
        // do we know whether the row (and the button) is gone. In onSuccess it is still there
        onSettled: () =>
          requestAnimationFrame(() => focusHeadingIfGone(button)),
      },
    );
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-8">
      <h1
        ref={heading}
        tabIndex={-1}
        className="text-3xl font-semibold outline-none"
      >
        Produkty do akceptacji
      </h1>

      {isPending ? (
        <PageSpinner />
      ) : pageGone ? (
        <div className="flex flex-col items-start gap-2">
          <p className="text-muted-foreground">
            Ta strona listy już nie istnieje.
          </p>
          <Button variant="outline" onClick={() => setPage(1)}>
            Przejdź do pierwszej strony
          </Button>
        </div>
      ) : isError ? (
        <PageMessage
          heading="h2"
          icon={CloudAlertIcon}
          title="Nie udało się wczytać produktów"
          description={errorMessage(error)}
          action={<Button onClick={() => refetch()}>Spróbuj ponownie</Button>}
        />
      ) : (
        <div
          aria-busy={isPlaceholderData}
          className={cn(
            "flex flex-col gap-4 transition-opacity",
            isPlaceholderData && "opacity-60",
          )}
        >
          <p role="status" className="text-sm text-muted-foreground">
            Oczekujące: {data.count}
          </p>

          {data.results.length === 0 ? (
            <p className="py-12 text-center text-muted-foreground">
              Brak produktów do akceptacji.
            </p>
          ) : (
            <ul className="flex flex-col gap-4">
              {data.results.map((product) => {
                const submitter =
                  product.submitted_by?.username ?? "Usunięty użytkownik";
                const busy =
                  publish.isPending && publish.variables?.id === product.id;
                return (
                  <li
                    key={product.id}
                    className="flex flex-col gap-3 rounded-2xl border bg-card p-4"
                  >
                    <div className="flex flex-col gap-1">
                      <Link
                        href={`/manage/products/${product.id}`}
                        className="w-fit text-lg font-medium underline underline-offset-4"
                      >
                        {product.name}
                      </Link>
                      <p className="text-sm text-muted-foreground">
                        {product.category.name} ·{" "}
                        {product.price_from
                          ? `od ${formatPrice(product.price_from)}`
                          : "Brak ceny"}
                      </p>
                      <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                        <span>Zgłosił: {submitter}</span>
                        {product.submitted_at && (
                          <time
                            dateTime={product.submitted_at}
                            className="text-muted-foreground"
                          >
                            {dateFormat.format(new Date(product.submitted_at))}
                          </time>
                        )}
                        <AvailabilityBadge
                          availability={product.availability}
                        />
                      </p>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      {/* All the buttons wait for a publish in progress: the callbacks of
                          mutate() belong to the latest call only, so a second click would
                          swallow the toast and the focus handling of the first one */}
                      <Button
                        aria-label={`Opublikuj produkt: ${product.name}`}
                        disabled={publish.isPending}
                        onClick={(event) =>
                          publishProduct(product, event.currentTarget)
                        }
                      >
                        {busy && <Spinner data-icon="inline-start" />}
                        Opublikuj
                      </Button>
                      <Button
                        variant="outline"
                        aria-label={`Odrzuć produkt: ${product.name}`}
                        disabled={publish.isPending}
                        onClick={(event) => {
                          rejectOpener.current = event.currentTarget;
                          setRejecting(product);
                        }}
                      >
                        Odrzuć…
                      </Button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}

          <PageNav
            page={page}
            totalPages={totalPages}
            hasPrevious={data.previous !== null}
            hasNext={data.next !== null}
            onPageChange={setPage}
          />
        </div>
      )}

      <RejectProductDialog
        product={rejecting}
        returnFocusTo={rejectOpener}
        onClose={() => {
          setRejecting(null);
          // After a 409 the list was refreshed under the open dialog and the row of the
          // "Odrzuć…" button is gone: finalFocus has nothing to return to
          const opener = rejectOpener.current;
          if (opener) {
            requestAnimationFrame(() => focusHeadingIfGone(opener));
          }
        }}
        onRejected={() => {
          setRejecting(null);
          focusHeading();
        }}
      />
    </div>
  );
}
