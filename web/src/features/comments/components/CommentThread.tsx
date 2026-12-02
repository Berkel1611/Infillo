import { useId, useRef, useState } from "react";

import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";

import type { Comment } from "../types";
import { CommentForm } from "./CommentForm";

const dateFormat = new Intl.DateTimeFormat("pl-PL", {
  dateStyle: "medium",
  timeStyle: "short",
});

type CommentThreadProps = {
  comment: Comment;
  productId: number;
  /** false when replying is switched off for the whole product (a draft) */
  canReply: boolean;
};

/** One comment and, below it, its replies: the component renders itself for each reply, so the
 *  depth is whatever the API sends (at most 3 levels). */
export function CommentThread({
  comment,
  productId,
  canReply,
}: CommentThreadProps) {
  const [replying, setReplying] = useState(false);
  const replyButton = useRef<HTMLButtonElement>(null);
  const formId = useId();
  const author = comment.author?.username ?? "Usunięty użytkownik";

  function closeReply() {
    setReplying(false);
    replyButton.current?.focus(); // the form disappears: keep the keyboard user's place
  }

  return (
    <li className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
        <span className="font-medium">{author}</span>
        <time dateTime={comment.created_at} className="text-muted-foreground">
          {dateFormat.format(new Date(comment.created_at))}
        </time>
        {comment.status === "pending" && (
          <Badge variant="secondary">Oczekuje na akceptację</Badge>
        )}
        {comment.status === "rejected" && (
          <Badge variant="destructive">Odrzucony</Badge>
        )}
      </div>

      {/* Plain text: React escapes it, so <script> shows up as text. whitespace-pre-wrap keeps
          the author's line breaks; break-words stops a long string from widening the page */}
      <p className="[overflow-wrap:anywhere] break-words whitespace-pre-wrap">
        {comment.body}
      </p>

      {comment.status === "rejected" && comment.rejection_reason && (
        <p className="text-sm text-muted-foreground">
          Powód: {comment.rejection_reason}
        </p>
      )}

      {canReply && comment.can_reply && (
        <div className="flex flex-col gap-3">
          <Button
            ref={replyButton}
            variant="ghost"
            size="sm"
            className="w-fit"
            aria-expanded={replying}
            aria-controls={replying ? formId : undefined}
            aria-label={`Odpowiedz użytkownikowi ${author}`}
            onClick={() => setReplying((open) => !open)}
          >
            Odpowiedz
          </Button>
          {replying && (
            <div id={formId}>
              <CommentForm
                productId={productId}
                parentId={comment.id}
                label="Twoja odpowiedź"
                submitLabel="Wyślij odpowiedź"
                autoFocus
                onDone={closeReply}
                onCancel={closeReply}
              />
            </div>
          )}
        </div>
      )}

      {comment.replies.length > 0 && (
        // Indent only a little on a phone, so three levels still fit
        <ul className="mt-2 flex flex-col gap-5 border-l pl-3 sm:pl-6">
          {comment.replies.map((reply) => (
            <CommentThread
              key={reply.id}
              comment={reply}
              productId={productId}
              canReply={canReply}
            />
          ))}
        </ul>
      )}
    </li>
  );
}
