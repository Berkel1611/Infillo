"use client";

import Image from "next/image";
import { useEffect, useId, useState } from "react";
import { HugeiconsIcon } from "@hugeicons/react";
import { ArrowLeft01Icon, ArrowRight01Icon } from "@hugeicons/core-free-icons";

import { useMediaQuery } from "@/shared/hooks/use-media-query";
import { Button } from "@/shared/ui/button";
import {
  Carousel,
  CarouselContent,
  CarouselItem,
  useCarousel,
  type CarouselApi,
} from "@/shared/ui/carousel";
import type { GalleryImage } from "../types";
import { ImageViewer } from "./ImageViewer";

type Props = { images: GalleryImage[]; productName: string };

/**
 * Looping slider of a product's images: 1 card on a phone, 2 from `md`, 3 from `lg`,
 * one card per move. Embla quietly turns `loop` off when it has too few slides, so the list is
 * repeated until there are at least twice as many cards as fit on the screen (checked in the
 * spike: with fewer cards the loop does not start). Copies are hidden from assistive tech.
 */
export function ProductSlider({ images, productName }: Props) {
  const isMedium = useMediaQuery("(min-width: 768px)");
  const isLarge = useMediaQuery("(min-width: 1024px)");
  const perView = isLarge ? 3 : isMedium ? 2 : 1;
  const total = images.length;
  const scrolls = total > perView; // otherwise everything is on screen: no arrows, no loop
  const copies = scrolls ? Math.ceil((2 * perView) / total) : 1;

  if (total === 0) return null;
  return (
    // A new key resets the carousel (and its position) when the layout changes
    <SliderBody
      key={`${perView}-${copies}-${total}`}
      images={images}
      productName={productName}
      copies={copies}
      scrolls={scrolls}
    />
  );
}

type BodyProps = Props & { copies: number; scrolls: boolean };

function SliderBody({ images, productName, copies, scrolls }: BodyProps) {
  const headingId = useId();
  const total = images.length;
  const [api, setApi] = useState<CarouselApi>();
  const [selected, setSelected] = useState(0);
  const [viewer, setViewer] = useState({ open: false, index: 0 });

  useEffect(() => {
    if (!api) return;
    const update = () => setSelected(api.selectedScrollSnap());
    api.on("select", update);
    api.on("reInit", update);
    return () => {
      api.off("select", update);
      api.off("reInit", update);
    };
  }, [api]);

  // Cards are numbered through all copies; the image number repeats every `total` cards
  const position = (selected % total) + 1;

  return (
    <>
      <Carousel
        setApi={setApi}
        opts={{ loop: scrolls, align: "start", watchDrag: scrolls }}
        aria-labelledby={headingId}
        tabIndex={0}
        className="space-y-4 rounded-2xl focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        <div className="flex items-center justify-between gap-4">
          <h2 id={headingId} className="text-lg font-semibold">
            Zdjęcia produktu
          </h2>
          {scrolls && <Controls position={position} total={total} />}
        </div>

        <CarouselContent>
          {Array.from({ length: copies }, (_, copy) =>
            images.map((image, index) => (
              <CarouselItem
                key={`${copy}-${image.id}`}
                className="flex md:basis-1/2 lg:basis-1/3"
                // Copies only exist to make the loop work: hide them from readers and focus
                aria-hidden={copy > 0 || undefined}
                inert={copy > 0}
              >
                <figure className="flex w-full flex-col gap-3 rounded-2xl bg-card p-3 text-card-foreground ring-1 ring-foreground/10">
                  {/* Embla swallows the click that ends a drag, so only a real click opens it */}
                  <button
                    type="button"
                    onClick={() => setViewer({ open: true, index })}
                    aria-label={`Powiększ zdjęcie ${index + 1} z ${total}`}
                    className="relative aspect-4/3 w-full cursor-zoom-in overflow-hidden rounded-xl bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                  >
                    <Image
                      src={image.url}
                      alt=""
                      fill
                      sizes="(min-width: 1024px) 33vw, (min-width: 768px) 50vw, 100vw"
                      unoptimized // the backend already resized it; Next would not fetch local URLs
                      className="object-contain"
                    />
                  </button>
                  {image.description && (
                    <figcaption className="text-sm break-words whitespace-pre-line">
                      {image.description}
                    </figcaption>
                  )}
                </figure>
              </CarouselItem>
            )),
          )}
        </CarouselContent>

        {scrolls && (
          <p className="sr-only" aria-live="polite">
            Zdjęcie {position} z {total}
          </p>
        )}
      </Carousel>

      {/* Outside Carousel: key presses in the window bubble through the React tree, and the
        carousel would move behind it */}
      <ImageViewer
        images={images}
        productName={productName}
        open={viewer.open}
        index={viewer.index}
        onIndexChange={(index) => setViewer({ open: true, index })}
        onOpenChange={(open) => setViewer((current) => ({ ...current, open }))}
      />
    </>
  );
}

function Controls({ position, total }: { position: number; total: number }) {
  const { scrollPrev, scrollNext } = useCarousel();

  return (
    <div className="flex items-center gap-2">
      <span
        aria-hidden="true"
        className="text-sm text-muted-foreground tabular-nums"
      >
        {position} / {total}
      </span>
      <Button
        type="button"
        variant="outline"
        size="icon-sm"
        onClick={scrollPrev}
        aria-label="Poprzednie zdjęcie"
      >
        <HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} />
      </Button>
      <Button
        type="button"
        variant="outline"
        size="icon-sm"
        onClick={scrollNext}
        aria-label="Następne zdjęcie"
      >
        <HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} />
      </Button>
    </div>
  );
}
