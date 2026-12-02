"use client";

import { CloudAlertIcon } from "@hugeicons/core-free-icons";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { PAGE_SIZE } from "@/features/catalog/types";
import {
  useApproveComment,
  usePendingComments,
} from "@/features/comments/hooks";
import type { PendingComment } from "@/features/comments/types";
import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import { cn } from "@/shared/lib/utils";
import { Button } from "@/shared/ui/button";
import { PageNav } from "@/shared/ui/page-nav";
import { Spinner } from "@/shared/ui/spinner";

import { RejectDialog } from "./RejectDialog";

const dateFormat = new Intl.DateTimeFormat("pl-PL", {
  dateStyle: "medium",
  timeStyle: "short",
});

export function PendingCommentsPage() {
  const heading = useRef<HTMLHeadingElement>(null);
  const rejectOpener = useRef<HTMLElement | null>(null);
  const [page, setPage] = useState(1);
  const [rejecting, setRejecting] = useState<PendingComment | null>(null);
  const { data, error, isPending, isError, isPlaceholderData, refetch } =
    usePendingComments(page);
  const approve = useApproveComment();

  // The last comment of a page can leave the queue (a decision, or another moderator was
  // faster): the API answers 404 for a page that no longer exists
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

  function approveComment(comment: PendingComment, button: HTMLElement) {
    approve.mutate(comment.id, {
      onSuccess: () => {
        toast.success("Komentarz zaakceptowany.");
        focusHeadingIfGone(button);
      },
      // The list is refreshed anyway (see useApproveComment): for COMMENT_NOT_PENDING the
      // comment simply disappears and the message says why
      onError: (err) => {
        toast.error(errorMessage(err));
        focusHeadingIfGone(button);
      },
    });
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-8">
      <h1
        ref={heading}
        tabIndex={-1}
        className="text-3xl font-semibold outline-none"
      >
        Komentarze do akceptacji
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
          title="Nie udało się wczytać komentarzy"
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
              Brak komentarzy do akceptacji.
            </p>
          ) : (
            <ul className="flex flex-col gap-4">
              {data.results.map((comment) => {
                const author =
                  comment.author?.username ?? "Usunięty użytkownik";
                const busy =
                  approve.isPending && approve.variables === comment.id;
                return (
                  <li
                    key={comment.id}
                    className="flex flex-col gap-3 rounded-2xl border bg-card p-4"
                  >
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
                      <span className="font-medium">{author}</span>
                      <time
                        dateTime={comment.created_at}
                        className="text-muted-foreground"
                      >
                        {dateFormat.format(new Date(comment.created_at))}
                      </time>
                      <span className="text-muted-foreground">
                        pod produktem{" "}
                        <Link
                          href={`/products/${comment.product.id}`}
                          className="font-medium text-foreground underline underline-offset-4"
                        >
                          {comment.product.name}
                        </Link>
                      </span>
                    </div>

                    {/* Plain text, see CommentThread */}
                    <p className="[overflow-wrap:anywhere] break-words whitespace-pre-wrap">
                      {comment.body}
                    </p>

                    <div className="flex flex-wrap gap-2">
                      <Button
                        aria-label={`Zaakceptuj komentarz użytkownika ${author}`}
                        disabled={busy}
                        onClick={(event) =>
                          approveComment(comment, event.currentTarget)
                        }
                      >
                        {busy && <Spinner data-icon="inline-start" />}
                        Zaakceptuj
                      </Button>
                      <Button
                        variant="outline"
                        aria-label={`Odrzuć komentarz użytkownika ${author}`}
                        disabled={busy}
                        onClick={(event) => {
                          rejectOpener.current = event.currentTarget;
                          setRejecting(comment);
                        }}
                      >
                        Odrzuć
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

      <RejectDialog
        comment={rejecting}
        returnFocusTo={rejectOpener}
        onClose={() => setRejecting(null)}
        onRejected={() => {
          setRejecting(null);
          focusHeading();
        }}
      />
    </div>
  );
}
