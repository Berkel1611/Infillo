// No "use client": only client components import this one, and a "use client" file may not take
// function props (Next would read them as Server Actions)
import { useEffect, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import { applyServerErrors } from "@/shared/api/apply-server-errors";
import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import { FormAlert } from "@/shared/ui/form-alert";
import { FormField } from "@/shared/ui/form-field";
import { Spinner } from "@/shared/ui/spinner";
import { Textarea } from "@/shared/ui/textarea";

import { useCreateComment } from "../hooks";
import { COMMENT_MAX_LENGTH } from "../types";

type CommentFormProps = {
  productId: number;
  /** Set for a reply; a top-level comment has none. */
  parentId?: number;
  label: string;
  submitLabel: string;
  /** Focus the field when the form appears (a reply opened by the user). */
  autoFocus?: boolean;
  onDone?: () => void;
  onCancel?: () => void;
};

type FormValues = { body: string };

// The API counts characters after trimming, and Python counts code points, so an emoji is one
// character there: Array.from does the same here (string.length would count it twice)
function length(value: string): number {
  return Array.from(value.trim()).length;
}

const bodyRules = {
  validate: {
    notEmpty: (value: string) =>
      length(value) > 0 || "Napisz treść komentarza.",
    notTooLong: (value: string) =>
      length(value) <= COMMENT_MAX_LENGTH ||
      `Komentarz może mieć najwyżej ${COMMENT_MAX_LENGTH} znaków.`,
  },
};

export function CommentForm({
  productId,
  parentId,
  label,
  submitLabel,
  autoFocus = false,
  onDone,
  onCancel,
}: CommentFormProps) {
  const createComment = useCreateComment(productId);
  const [generalError, setGeneralError] = useState<unknown>(null);
  const {
    register,
    handleSubmit,
    setError,
    setFocus,
    reset,
    control,
    formState: { errors },
  } = useForm<FormValues>({ defaultValues: { body: "" } });
  const body = useWatch({ control, name: "body" }); // for the character counter

  useEffect(() => {
    if (autoFocus) {
      setFocus("body");
    }
  }, [autoFocus, setFocus]);

  const onSubmit = handleSubmit((data) => {
    setGeneralError(null);
    createComment.mutate(
      { body: data.body, parent_id: parentId ?? null },
      {
        onSuccess: (comment) => {
          reset();
          toast.success(
            comment.status === "pending"
              ? "Komentarz czeka na akceptację moderatora."
              : "Komentarz dodany.",
          );
          onDone?.();
        },
        onError: (error) => {
          if (!applyServerErrors(error, setError, ["body"])) {
            setGeneralError(error);
          }
        },
      },
    );
  });

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {generalError !== null && (
        <FormAlert title="Nie udało się dodać komentarza">
          {errorMessage(generalError)}
        </FormAlert>
      )}
      <FormField
        label={label}
        description={`${length(body)} / ${COMMENT_MAX_LENGTH}`}
        error={errors.body?.message}
      >
        {(control) => (
          <Textarea {...control} rows={3} {...register("body", bodyRules)} />
        )}
      </FormField>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={createComment.isPending}>
          {createComment.isPending && <Spinner data-icon="inline-start" />}
          {createComment.isPending ? "Wysyłanie..." : submitLabel}
        </Button>
        {onCancel && (
          <Button type="button" variant="outline" onClick={onCancel}>
            Anuluj
          </Button>
        )}
      </div>
    </form>
  );
}
