"use client";

import Image from "next/image";
import { useState } from "react";
import { toast } from "sonner";

import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import { FormField } from "@/shared/ui/form-field";
import { Spinner } from "@/shared/ui/spinner";
import { Textarea } from "@/shared/ui/textarea";

import { useUpdateImage } from "../hooks";
import { DESCRIPTION_MAX_LENGTH, type GalleryImage } from "../types";

type ImageCardProps = {
  productId: number;
  image: GalleryImage;
  /** 1-based position in the list: names the buttons for screen readers. */
  position: number;
  onDelete: (image: GalleryImage, trigger: HTMLElement) => void;
};

/** A thumbnail with its editable description and a delete button. */
export function ImageCard({
  productId,
  image,
  position,
  onDelete,
}: ImageCardProps) {
  const update = useUpdateImage();
  const [description, setDescription] = useState(image.description);
  const [error, setError] = useState<unknown>(null);
  const changed = description !== image.description;

  function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!changed || update.isPending) return;
    setError(null);
    update.mutate(
      { productId, imageId: image.id, description: description.trim() },
      {
        onSuccess: (saved) => {
          setDescription(saved.description);
          toast.success(`Zapisano opis zdjęcia ${position}.`);
        },
        onError: setError,
      },
    );
  }

  return (
    <li className="flex flex-col gap-3 rounded-2xl border bg-card p-4">
      <div className="relative aspect-4/3 overflow-hidden rounded-xl bg-muted">
        <Image
          src={image.thumbnail_url}
          alt={`Zdjęcie ${position}`}
          fill
          sizes="(min-width: 768px) 33vw, 100vw"
          unoptimized
          className="object-contain"
        />
      </div>
      <form onSubmit={save} noValidate className="flex flex-col gap-3">
        <FormField
          label={`Opis zdjęcia ${position}`}
          error={error !== null ? errorMessage(error) : undefined}
        >
          {(control) => (
            <Textarea
              {...control}
              value={description}
              maxLength={DESCRIPTION_MAX_LENGTH}
              onChange={(event) => setDescription(event.target.value)}
            />
          )}
        </FormField>
        <div className="flex flex-wrap gap-2">
          <Button
            type="submit"
            size="sm"
            disabled={!changed || update.isPending}
          >
            {update.isPending && <Spinner data-icon="inline-start" />}
            Zapisz opis
            <span className="sr-only"> zdjęcia {position}</span>
          </Button>
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={(event) => onDelete(image, event.currentTarget)}
          >
            Usuń
            <span className="sr-only"> zdjęcie {position}</span>
          </Button>
        </div>
      </form>
    </li>
  );
}
