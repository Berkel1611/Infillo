"use client";

import Image from "next/image";
import type { KeyboardEvent } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { ArrowLeft01Icon, ArrowRight01Icon } from "@hugeicons/core-free-icons";

import { Button } from "@/shared/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/shared/ui/dialog";
import type { GalleryImage } from "../types";

type Props = {
  images: GalleryImage[];
  productName: string;
  open: boolean;
  /** Index into `images`; kept while the window closes, so the content does not flash empty */
  index: number;
  onIndexChange: (index: number) => void;
  onOpenChange: (open: boolean) => void;
};

/**
 * Window with one image at full size, its whole description and arrows to browse the
 * product's images (wrapping around). Controlled by the parent, so the slider and the
 * management pages can both use it.
 */
export function ImageViewer({
  images,
  productName,
  open,
  index,
  onIndexChange,
  onOpenChange,
}: Props) {
  const total = images.length;
  const image = images[index];
  if (!image) return null;

  const browsable = total > 1;
  const go = (step: number) => onIndexChange((index + step + total) % total);

  function handleKeyDown(event: KeyboardEvent) {
    if (!browsable) return;
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      go(-1);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      go(1);
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        onKeyDown={handleKeyDown}
        className="max-h-[calc(100dvh-2rem)] gap-4 overflow-y-auto sm:max-w-4xl"
      >
        <DialogTitle className="pr-10">{productName}</DialogTitle>

        <div className="relative flex items-center justify-center rounded-2xl bg-muted">
          <Image
            src={image.url}
            alt={`${productName} — zdjęcie ${index + 1} z ${total}`}
            width={image.width}
            height={image.height}
            unoptimized // the backend already resized it
            className="h-auto max-h-[60dvh] w-auto max-w-full object-contain"
          />
          {browsable && (
            <>
              <Button
                type="button"
                variant="secondary"
                size="icon"
                className="absolute top-1/2 left-2 -translate-y-1/2 rounded-full"
                onClick={() => go(-1)}
                aria-label="Poprzednie zdjęcie"
              >
                <HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} />
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="icon"
                className="absolute top-1/2 right-2 -translate-y-1/2 rounded-full"
                onClick={() => go(1)}
                aria-label="Następne zdjęcie"
              >
                <HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} />
              </Button>
            </>
          )}
        </div>

        {browsable && (
          <p
            className="text-center text-sm text-muted-foreground tabular-nums"
            aria-live="polite"
          >
            <span className="sr-only">Zdjęcie </span>
            {index + 1} / {total}
          </p>
        )}

        {image.description && (
          // Focusable so the keyboard can scroll a long description
          <div
            tabIndex={0}
            className="max-h-[25dvh] overflow-y-auto rounded-lg text-sm break-words whitespace-pre-line focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            {image.description}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
