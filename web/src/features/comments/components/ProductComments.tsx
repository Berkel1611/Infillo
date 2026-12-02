"use client";

import { useEffect, useRef, useState } from "react";

import { PAGE_SIZE } from "@/features/catalog/types";
import { useCurrentUser } from "@/features/auth/hooks";
import { withNext } from "@/features/auth/redirect";
import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { cn } from "@/shared/lib/utils";
import { Button } from "@/shared/ui/button";
import { PageNav } from "@/shared/ui/page-nav";
import { Spinner } from "@/shared/ui/spinner";
import Link from "next/link";

import { useComments } from "../hooks";
import { CommentForm } from "./CommentForm";
import { CommentThread } from "./CommentThread";

type ProductCommentsProps = {
  productId: number;
  isPublished: boolean;
};

export function ProductComments({
  productId,
  isPublished,
}: ProductCommentsProps) {
  const section = useRef<HTMLElement>(null);
  const [page, setPage] = useState(1);
  const scrolled = useRef(false);
  const { data: user, isPending: userPending } = useCurrentUser();
  const { data, error, isPending, isError, isPlaceholderData, refetch } =
    useComments(productId, page);

  // A link like /products/1#comments (from a notification) arrives before this section exists,
  // so the browser cannot scroll to it. Wait until the comments are loaded: by then the page
  // above has its final height (the description renders after the first paint)
  useEffect(() => {
    if (
      !isPending &&
      !scrolled.current &&
      window.location.hash === "#comments"
    ) {
      scrolled.current = true;
      section.current?.scrollIntoView();
    }
  }, [isPending]);

  // The last comment of a page can disappear (e.g. it gets rejected): the API answers 404
  const pageGone =
    isError && page > 1 && error instanceof ApiError && error.status === 404;
  const totalPages = data ? Math.max(1, Math.ceil(data.count / PAGE_SIZE)) : 1;

  return (
    <section
      id="comments"
      ref={section}
      aria-labelledby="comments-heading"
      className="flex scroll-mt-4 flex-col gap-5 border-t pt-6"
    >
      <h2 id="comments-heading" className="text-xl font-semibold">
        Komentarze
      </h2>

      {/* While the session is being checked (userPending) neither the form nor the invitation
          is shown, so a logged-in user does not see "Zaloguj się" for a moment */}
      {!isPublished ? (
        <p className="text-muted-foreground">
          Ten produkt nie jest opublikowany, więc nie można go jeszcze
          komentować.
        </p>
      ) : userPending ? null : user ? (
        <CommentForm
          productId={productId}
          label="Dodaj komentarz"
          submitLabel="Dodaj komentarz"
        />
      ) : (
        <p className="text-muted-foreground">
          <Link
            href={withNext("/login", `/products/${productId}`)}
            className="font-medium text-foreground underline underline-offset-4"
          >
            Zaloguj się
          </Link>
          , aby dodać komentarz.
        </p>
      )}

      {isPending ? (
        <div className="flex justify-center py-6">
          <Spinner className="size-6" />
        </div>
      ) : pageGone ? (
        <div className="flex flex-col items-start gap-2">
          <p className="text-muted-foreground">
            Ta strona komentarzy już nie istnieje.
          </p>
          <Button variant="outline" onClick={() => setPage(1)}>
            Przejdź do pierwszej strony
          </Button>
        </div>
      ) : isError ? (
        <div className="flex flex-col items-start gap-2">
          <p role="alert" className="text-muted-foreground">
            {errorMessage(error)}
          </p>
          <Button variant="outline" onClick={() => refetch()}>
            Spróbuj ponownie
          </Button>
        </div>
      ) : data.results.length === 0 ? (
        <p className="text-muted-foreground">
          {isPublished
            ? "Nie ma jeszcze komentarzy. Bądź pierwszy!"
            : "Brak komentarzy."}
        </p>
      ) : (
        <div
          aria-busy={isPlaceholderData}
          className={cn(
            "flex flex-col gap-5 transition-opacity",
            isPlaceholderData && "opacity-60",
          )}
        >
          <ul className="flex flex-col gap-6">
            {data.results.map((comment) => (
              <CommentThread
                key={comment.id}
                comment={comment}
                productId={productId}
                canReply={isPublished}
              />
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
      )}
    </section>
  );
}
