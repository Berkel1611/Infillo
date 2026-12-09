"use client";

import { useRef, useState } from "react";
import { toast } from "sonner";

import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import { FormAlert } from "@/shared/ui/form-alert";
import { FormField } from "@/shared/ui/form-field";
import { Spinner } from "@/shared/ui/spinner";
import { Textarea } from "@/shared/ui/textarea";

import { useUploadImage } from "../hooks";
import {
  DESCRIPTION_MAX_LENGTH,
  IMAGE_ACCEPT,
  MAX_IMAGES_PER_PRODUCT,
  MAX_UPLOAD_BYTES,
} from "../types";

const fileClass =
  "w-full rounded-xl border border-input bg-input/30 p-2 text-sm file:mr-3 file:rounded-full file:border-0 file:bg-secondary file:px-3 file:py-1 file:text-sm file:font-medium focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none aria-invalid:border-destructive";

/** One file at a time, with an optional description. */
export function ImageUploadForm({
  productId,
  count,
}: {
  productId: number;
  count: number;
}) {
  const upload = useUploadImage();
  const [file, setFile] = useState<File | null>(null);
  const [description, setDescription] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [missingFile, setMissingFile] = useState(false);
  // Changing the key gives the file input a fresh, empty state (a file input cannot be cleared
  // through React state)
  const [inputKey, setInputKey] = useState(0);
  // A second click can arrive before React re-renders the button as disabled
  const busy = useRef(false);

  const full = count >= MAX_IMAGES_PER_PRODUCT;

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy.current || full) return;
    setError(null);
    if (!file) {
      setMissingFile(true);
      return;
    }
    // The API refuses it anyway, but only after the whole file travelled (up to the 60 s limit)
    if (file.size > MAX_UPLOAD_BYTES) {
      setError(new ApiError(400, "IMAGE_TOO_LARGE"));
      return;
    }
    busy.current = true;
    upload.mutate(
      { productId, file, description: description.trim() },
      {
        onSuccess: () => {
          toast.success("Wgrano zdjęcie.");
          setFile(null);
          setDescription("");
          setInputKey((key) => key + 1);
        },
        onError: setError,
        onSettled: () => {
          busy.current = false;
        },
      },
    );
  }

  return (
    <form
      onSubmit={submit}
      noValidate
      aria-labelledby="upload-heading"
      className="flex flex-col gap-4 rounded-2xl border bg-card p-5"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="upload-heading" className="text-xl font-semibold">
          Wgraj zdjęcie
        </h2>
        <p className="text-sm text-muted-foreground">
          Zdjęcia: {count} / {MAX_IMAGES_PER_PRODUCT}
        </p>
      </div>

      {error !== null && (
        <FormAlert title="Nie udało się wgrać zdjęcia">
          {errorMessage(error)}
        </FormAlert>
      )}
      {full && (
        <p role="status" className="text-sm text-muted-foreground">
          Produkt ma już najwięcej zdjęć. Usuń któreś, aby dodać następne.
        </p>
      )}

      <FormField
        label="Plik ze zdjęciem"
        description="JPEG, PNG lub WebP, do 10 MB."
        error={missingFile && !file ? "Wybierz plik ze zdjęciem." : undefined}
      >
        {(control) => (
          <input
            {...control}
            key={inputKey}
            type="file"
            accept={IMAGE_ACCEPT}
            disabled={full}
            className={fileClass}
            onChange={(event) => {
              setFile(event.target.files?.[0] ?? null);
              setMissingFile(false);
            }}
          />
        )}
      </FormField>

      <FormField
        label="Opis (opcjonalny)"
        description="Widoczny pod zdjęciem w sliderze."
      >
        {(control) => (
          <Textarea
            {...control}
            value={description}
            maxLength={DESCRIPTION_MAX_LENGTH}
            disabled={full}
            onChange={(event) => setDescription(event.target.value)}
          />
        )}
      </FormField>

      <div>
        <Button type="submit" disabled={full || upload.isPending}>
          {upload.isPending && <Spinner data-icon="inline-start" />}
          {upload.isPending ? "Wgrywanie..." : "Wgraj"}
        </Button>
      </div>
    </form>
  );
}
