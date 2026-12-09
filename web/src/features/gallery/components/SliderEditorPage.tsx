"use client";

import {
  CloudAlertIcon,
  LockIcon,
  PackageSearchIcon,
} from "@hugeicons/core-free-icons";
import Image from "next/image";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useLayoutEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { useManagedCategories, useProduct } from "@/features/catalog/hooks";
import { positiveInt } from "@/features/catalog/urls";
import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import { Button } from "@/shared/ui/button";
import { FormAlert } from "@/shared/ui/form-alert";
import { Spinner } from "@/shared/ui/spinner";

import { useProductImages, useSetSlider, useSlider } from "../hooks";
import type { GalleryImage } from "../types";
import { ProductSlider } from "./ProductSlider";

const backToList = (
  <Button render={<Link href="/manage/products" />} nativeButton={false}>
    Wróć do listy produktów
  </Button>
);

/** Choosing and ordering the images of a product's slider. */
export function SliderEditorPage() {
  const { id } = useParams<{ id: string }>();
  const productId = positiveInt(id);
  const product = useProduct(productId);
  const categories = useManagedCategories();
  const images = useProductImages(productId);
  const slider = useSlider(productId);

  if (productId === null || isNotFound(product.error)) {
    return <NotFound />;
  }
  const failed = [product, categories, images, slider].find((q) => q.isError);
  if (failed) {
    return (
      <PageMessage
        icon={CloudAlertIcon}
        title="Nie udało się wczytać slidera"
        description={errorMessage(failed.error)}
        action={
          <Button onClick={() => failed.refetch()}>Spróbuj ponownie</Button>
        }
      />
    );
  }
  if (!product.data || !categories.data || !images.data || !slider.data) {
    return <PageSpinner />;
  }
  // The API refuses changes in a category the user does not manage (403): say it up front
  if (!categories.data.some((c) => c.id === product.data.category.id)) {
    return (
      <PageMessage
        icon={LockIcon}
        title="Brak dostępu do tego produktu"
        description="Nie zarządzasz kategorią, w której jest ten produkt."
        action={backToList}
      />
    );
  }

  const savedIds = slider.data.items.map((image) => image.id);
  return (
    <SliderEditor
      productId={productId}
      productName={product.data.name}
      images={images.data}
      savedIds={savedIds}
    />
  );
}

type Target = { id: number; prefer: "left" | "right" } | null;

function SliderEditor({
  productId,
  productName,
  images,
  savedIds,
}: {
  productId: number;
  productName: string;
  images: GalleryImage[];
  savedIds: number[];
}) {
  const setSlider = useSetSlider();
  // null = no local changes: the page follows the server. The first edit starts a draft, which a
  // refetch (window focus, another manager) must not throw away; `base` is the server state
  // the draft was started from.
  const [draft, setDraft] = useState<{ ids: number[]; base: string } | null>(
    null,
  );
  const [error, setError] = useState<unknown>(null);
  const root = useRef<HTMLDivElement>(null);
  const sliderHeading = useRef<HTMLHeadingElement>(null);
  const othersHeading = useRef<HTMLHeadingElement>(null);
  // Where the focus goes after the next render: the moved button, or a heading when the
  // button the user pressed is gone (removed or added images change lists)
  const pendingFocus = useRef<{
    target: Target;
    fallback: React.RefObject<HTMLHeadingElement | null>;
  } | null>(null);

  const byId = new Map(images.map((image) => [image.id, image]));
  const savedKey = savedIds.join(",");
  // An image deleted meanwhile is dropped here, so it is also dropped from what is saved:
  // otherwise every save would be refused (IMAGE_NOT_FOUND) with no way out
  const ids = (draft?.ids ?? savedIds).filter((id) => byId.has(id));
  const inSlider = ids.flatMap((id) => byId.get(id) ?? []);
  const others = images.filter((image) => !ids.includes(image.id));
  const dirty = ids.join(",") !== savedKey;
  const changedElsewhere = draft !== null && draft.base !== savedKey;

  function edit(next: number[]) {
    setDraft({ ids: next, base: draft?.base ?? savedKey });
  }

  useLayoutEffect(() => {
    const pending = pendingFocus.current;
    if (!pending) return;
    pendingFocus.current = null;
    const { target, fallback } = pending;
    if (target) {
      const order =
        target.prefer === "left" ? ["left", "right"] : ["right", "left"];
      for (const action of order) {
        const button = root.current?.querySelector<HTMLButtonElement>(
          `[data-focus-key="${action}-${target.id}"]`,
        );
        if (button && !button.disabled) {
          button.focus();
          return;
        }
      }
    }
    fallback.current?.focus();
  });

  function move(id: number, direction: -1 | 1) {
    const from = ids.indexOf(id);
    const to = from + direction;
    if (to < 0 || to >= ids.length) return;
    const next = [...ids];
    [next[from], next[to]] = [next[to], next[from]];
    pendingFocus.current = {
      target: { id, prefer: direction === -1 ? "left" : "right" },
      fallback: sliderHeading,
    };
    edit(next);
  }

  function remove(id: number) {
    pendingFocus.current = { target: null, fallback: sliderHeading };
    edit(ids.filter((current) => current !== id));
  }

  function add(id: number) {
    pendingFocus.current = { target: null, fallback: othersHeading };
    edit([...ids, id]);
  }

  function save() {
    if (!dirty || setSlider.isPending) return;
    setError(null);
    setSlider.mutate(
      { productId, imageIds: ids },
      {
        // The hook has already refreshed the slider, so the page can follow the server again
        onSuccess: () => {
          setDraft(null);
          toast.success("Zapisano slider.");
        },
        onError: setError,
      },
    );
  }

  return (
    <div ref={root} className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-8">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold">Slider: {productName}</h1>
        <p className="text-muted-foreground">
          Klient widzi zdjęcia w kolejności z listy „W sliderze”. Zmiany
          zaczynają działać po zapisaniu.
        </p>
        <div className="flex flex-wrap gap-3">
          <Button
            variant="outline"
            render={<Link href={`/manage/products/${productId}/images`} />}
            nativeButton={false}
          >
            Wgraj zdjęcia
          </Button>
          <Button
            variant="outline"
            render={<Link href={`/manage/products/${productId}`} />}
            nativeButton={false}
          >
            Wróć do produktu
          </Button>
        </div>
      </div>

      {error !== null && (
        <FormAlert title="Nie udało się zapisać slidera">
          {errorMessage(error)}
        </FormAlert>
      )}

      <section
        aria-labelledby="in-slider-heading"
        className="flex flex-col gap-3"
      >
        <h2
          id="in-slider-heading"
          ref={sliderHeading}
          tabIndex={-1} // focus target after a change, not a Tab stop
          className="text-xl font-semibold outline-none"
        >
          W sliderze ({inSlider.length})
        </h2>
        {inSlider.length === 0 ? (
          <p className="text-muted-foreground">
            Slider jest pusty: klient nie zobaczy żadnego zdjęcia.
          </p>
        ) : (
          <ol className="flex flex-col gap-3">
            {inSlider.map((image, index) => (
              <li
                key={image.id}
                className="flex flex-wrap items-center gap-3 rounded-2xl border bg-card p-3"
              >
                <Thumb image={image} label={`Zdjęcie ${index + 1}`} />
                <p className="min-w-0 flex-1 truncate text-sm text-muted-foreground">
                  <span className="font-medium text-foreground">
                    {index + 1}.
                  </span>{" "}
                  {image.description || "Bez opisu"}
                </p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    data-focus-key={`left-${image.id}`}
                    disabled={index === 0}
                    onClick={() => move(image.id, -1)}
                  >
                    W lewo
                    <span className="sr-only"> zdjęcie {index + 1}</span>
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    data-focus-key={`right-${image.id}`}
                    disabled={index === inSlider.length - 1}
                    onClick={() => move(image.id, 1)}
                  >
                    W prawo
                    <span className="sr-only"> zdjęcie {index + 1}</span>
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => remove(image.id)}
                  >
                    Usuń ze slidera
                    <span className="sr-only"> zdjęcie {index + 1}</span>
                  </Button>
                </div>
              </li>
            ))}
          </ol>
        )}
      </section>

      <section aria-labelledby="others-heading" className="flex flex-col gap-3">
        <h2
          id="others-heading"
          ref={othersHeading}
          tabIndex={-1}
          className="text-xl font-semibold outline-none"
        >
          Pozostałe zdjęcia ({others.length})
        </h2>
        {others.length === 0 ? (
          <p className="text-muted-foreground">
            {images.length === 0
              ? "Produkt nie ma jeszcze wgranych zdjęć."
              : "Wszystkie zdjęcia są w sliderze."}
          </p>
        ) : (
          <ul className="flex flex-col gap-3">
            {others.map((image) => (
              <li
                key={image.id}
                className="flex flex-wrap items-center gap-3 rounded-2xl border bg-card p-3"
              >
                <Thumb image={image} label="Zdjęcie poza sliderem" />
                <p className="min-w-0 flex-1 truncate text-sm text-muted-foreground">
                  {image.description || "Bez opisu"}
                </p>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => add(image.id)}
                >
                  Dodaj do slidera
                  <span className="sr-only">
                    {" "}
                    zdjęcie: {image.description || "bez opisu"}
                  </span>
                </Button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={save} disabled={!dirty || setSlider.isPending}>
          {setSlider.isPending && <Spinner data-icon="inline-start" />}
          {setSlider.isPending ? "Zapisywanie..." : "Zapisz slider"}
        </Button>
        {dirty && (
          <p role="status" className="text-sm text-muted-foreground">
            Masz niezapisane zmiany.
            {changedElsewhere &&
              " Slider zmienił się w międzyczasie: zapisanie nadpisze tę zmianę."}
          </p>
        )}
      </div>

      <section
        aria-labelledby="preview-heading"
        className="flex flex-col gap-3"
      >
        <h2 id="preview-heading" className="text-xl font-semibold">
          Podgląd
        </h2>
        {inSlider.length === 0 ? (
          <p className="text-muted-foreground">
            Dodaj zdjęcia do slidera, aby zobaczyć podgląd.
          </p>
        ) : (
          <ProductSlider images={inSlider} productName={productName} />
        )}
      </section>
    </div>
  );
}

function Thumb({ image, label }: { image: GalleryImage; label: string }) {
  return (
    <div className="relative size-16 shrink-0 overflow-hidden rounded-lg bg-muted">
      <Image
        src={image.thumbnail_url}
        alt={label}
        fill
        sizes="64px"
        unoptimized
        className="object-contain"
      />
    </div>
  );
}

function isNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.code === "PRODUCT_NOT_FOUND";
}

function NotFound() {
  return (
    <PageMessage
      icon={PackageSearchIcon}
      title="Nie znaleziono produktu"
      description="Ten produkt nie istnieje albo nie masz do niego dostępu."
      action={backToList}
    />
  );
}
