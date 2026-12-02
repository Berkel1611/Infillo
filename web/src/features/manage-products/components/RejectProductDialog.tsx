// No "use client": only a client component imports this one, and a "use client" file may not
// take function props (Next would read them as Server Actions)
import { type RefObject, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import { useRejectProduct } from "@/features/catalog/hooks";
import { PRODUCT_REJECTION_REASON_MAX_LENGTH } from "@/features/catalog/types";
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

type RejectProductDialogProps = {
  /** The product to reject; null = the dialog is closed. */
  product: { id: number; name: string } | null;
  /** Where the focus goes when the dialog closes without a decision. */
  returnFocusTo: RefObject<HTMLElement | null>;
  onClose: () => void;
  /** The product was rejected (the lists are already refreshed). */
  onRejected: () => void;
};

type FormValues = { reason: string };

// The API counts characters after trimming (like for comments)
function length(value: string): number {
  return Array.from(value.trim()).length;
}

const reasonRules = {
  validate: (value: string) =>
    length(value) <= PRODUCT_REJECTION_REASON_MAX_LENGTH ||
    `Powód może mieć najwyżej ${PRODUCT_REJECTION_REASON_MAX_LENGTH} znaków.`,
};

/** "Odrzuć…" for a pending product: used on the product page and in the admin's queue. */
export function RejectProductDialog({
  product,
  returnFocusTo,
  onClose,
  onRejected,
}: RejectProductDialogProps) {
  return (
    <Dialog
      open={product !== null}
      onOpenChange={(open) => {
        if (!open) {
          onClose();
        }
      }}
    >
      {/* Esc and a click outside close the dialog (Base UI default); finalFocus brings the focus
          back to the "Odrzuć…" button that opened it */}
      <DialogContent finalFocus={returnFocusTo}>
        {/* The form lives inside the content, which is unmounted when closed: every opening
            starts with an empty field and no old error */}
        {product && (
          <RejectForm
            product={product}
            onClose={onClose}
            onRejected={onRejected}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function RejectForm({
  product,
  onClose,
  onRejected,
}: {
  product: { id: number; name: string };
  onClose: () => void;
  onRejected: () => void;
}) {
  const rejectProduct = useRejectProduct();
  const [generalError, setGeneralError] = useState<unknown>(null);
  const {
    register,
    handleSubmit,
    setError,
    control,
    formState: { errors },
  } = useForm<FormValues>({ defaultValues: { reason: "" } });
  const reason = useWatch({ control, name: "reason" }); // for the character counter

  const onSubmit = handleSubmit((data) => {
    setGeneralError(null);
    rejectProduct.mutate(
      { id: product.id, reason: data.reason.trim() },
      {
        onSuccess: () => {
          toast.success("Produkt odrzucony i wrócił do szkiców.");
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
        <DialogTitle>Odrzucić produkt?</DialogTitle>
        <DialogDescription>
          Produkt „{product.name}” wróci do szkiców i nie pojawi się w sklepie.
          Moderator, który go zgłosił, zobaczy powód, jeśli go podasz.
        </DialogDescription>
      </DialogHeader>

      {generalError !== null && (
        <FormAlert title="Nie udało się odrzucić produktu">
          {errorMessage(generalError)}
        </FormAlert>
      )}

      <FormField
        label="Powód (opcjonalnie)"
        description={`${length(reason)} / ${PRODUCT_REJECTION_REASON_MAX_LENGTH}`}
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
          disabled={rejectProduct.isPending}
        >
          {rejectProduct.isPending && <Spinner data-icon="inline-start" />}
          Odrzuć produkt
        </Button>
      </DialogFooter>
    </form>
  );
}
