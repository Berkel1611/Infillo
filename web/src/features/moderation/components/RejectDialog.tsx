// No "use client": only a client component imports this one, and a "use client" file may not
// take function props (Next would read them as Server Actions)
import { type RefObject, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import { useRejectComment } from "@/features/comments/hooks";
import {
  type PendingComment,
  REJECTION_REASON_MAX_LENGTH,
} from "@/features/comments/types";
import { applyServerErrors } from "@/shared/api/apply-server-errors";
import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/shared/ui/dialog";
import { FormAlert } from "@/shared/ui/form-alert";
import { FormField } from "@/shared/ui/form-field";
import { Spinner } from "@/shared/ui/spinner";
import { Textarea } from "@/shared/ui/textarea";

type RejectDialogProps = {
  comment: PendingComment | null; // null = closed
  /** Where the focus goes when the dialog closes without a decision. */
  returnFocusTo: RefObject<HTMLElement | null>;
  onClose: () => void;
  /** The comment was rejected (the list is already refreshed). */
  onRejected: () => void;
};

type FormValues = { reason: string };

// The API counts code points after trimming (like for comments): see CommentForm
function length(value: string): number {
  return Array.from(value.trim()).length;
}

const reasonRules = {
  validate: (value: string) =>
    length(value) <= REJECTION_REASON_MAX_LENGTH ||
    `Powód może mieć najwyżej ${REJECTION_REASON_MAX_LENGTH} znaków.`,
};

export function RejectDialog({
  comment,
  returnFocusTo,
  onClose,
  onRejected,
}: RejectDialogProps) {
  return (
    <Dialog
      open={comment !== null}
      onOpenChange={(open) => {
        if (!open) {
          onClose();
        }
      }}
    >
      {/* Esc and a click outside close the dialog (Base UI default); finalFocus brings the focus
          back to the "Odrzuć" button that opened it */}
      <DialogContent finalFocus={returnFocusTo}>
        {/* The form lives inside the content, which is unmounted when closed: every opening
            starts with an empty field and no old error */}
        {comment && (
          <RejectForm
            comment={comment}
            onClose={onClose}
            onRejected={onRejected}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function RejectForm({
  comment,
  onClose,
  onRejected,
}: {
  comment: PendingComment;
  onClose: () => void;
  onRejected: () => void;
}) {
  const rejectComment = useRejectComment();
  const [generalError, setGeneralError] = useState<unknown>(null);
  const {
    register,
    handleSubmit,
    setError,
    control,
    formState: { errors },
  } = useForm<FormValues>({ defaultValues: { reason: "" } });
  const reason = useWatch({ control, name: "reason" }); // for the character counter
  const author = comment.author?.username ?? "usunięty użytkownik";

  const onSubmit = handleSubmit((data) => {
    setGeneralError(null);
    rejectComment.mutate(
      { id: comment.id, reason: data.reason.trim() },
      {
        onSuccess: () => {
          toast.success("Komentarz odrzucony.");
          onRejected();
        },
        onError: (error) => {
          if (!applyServerErrors(error, setError, ["reason"])) {
            setGeneralError(error);
          }
        },
      },
    );
  });

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-6">
      <DialogHeader>
        <DialogTitle>Odrzucić komentarz?</DialogTitle>
        <DialogDescription>
          Komentarz użytkownika {author} nie pojawi się na stronie produktu.
          Autor zobaczy go jako odrzucony razem z powodem, jeśli go podasz.
        </DialogDescription>
      </DialogHeader>

      {generalError !== null && (
        <FormAlert title="Nie udało się odrzucić komentarza">
          {errorMessage(generalError)}
        </FormAlert>
      )}

      <FormField
        label="Powód (opcjonalnie)"
        description={`${length(reason)} / ${REJECTION_REASON_MAX_LENGTH}`}
        error={errors.reason?.message}
      >
        {(field) => (
          <Textarea
            {...field}
            rows={3}
            autoFocus
            {...register("reason", reasonRules)}
          />
        )}
      </FormField>

      <DialogFooter>
        <Button type="button" variant="outline" onClick={onClose}>
          Anuluj
        </Button>
        <Button
          type="submit"
          variant="destructive"
          disabled={rejectComment.isPending}
        >
          {rejectComment.isPending && <Spinner data-icon="inline-start" />}
          Odrzuć komentarz
        </Button>
      </DialogFooter>
    </form>
  );
}
