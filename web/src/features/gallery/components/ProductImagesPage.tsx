"use client";

import {
  CloudAlertIcon,
  LockIcon,
  PackageSearchIcon,
} from "@hugeicons/core-free-icons";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { useManagedCategories, useProduct } from "@/features/catalog/hooks";
import { positiveInt } from "@/features/catalog/urls";
import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/shared/ui/alert-dialog";
import { Button } from "@/shared/ui/button";
import { Spinner } from "@/shared/ui/spinner";

import { useDeleteImage, useProductImages } from "../hooks";
import type { GalleryImage } from "../types";
import { ImageCard } from "./ImageCard";
import { ImageUploadForm } from "./ImageUploadForm";

const backToList = (
  <Button render={<Link href="/manage/products" />} nativeButton={false}>
    Wróć do listy produktów
  </Button>
);

/** The photo base of a product: upload, descriptions, deleting. */
export function ProductImagesPage() {
  const { id } = useParams<{ id: string }>();
  const productId = positiveInt(id);
  const product = useProduct(productId);
  const categories = useManagedCategories();
  const images = useProductImages(productId);

  if (productId === null || isNotFound(product.error)) {
    return <NotFound />;
  }
  const failed = [product, categories, images].find((query) => query.isError);
  if (failed) {
    return (
      <PageMessage
        icon={CloudAlertIcon}
        title="Nie udało się wczytać zdjęć"
        description={errorMessage(failed.error)}
        action={
          <Button onClick={() => failed.refetch()}>Spróbuj ponownie</Button>
        }
      />
    );
  }
  if (!product.data || !categories.data || !images.data) {
    return <PageSpinner />;
  }
  // The API refuses images of a category the user does not manage (403): say it up front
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

  return (
    <ImagesView
      productId={productId}
      productName={product.data.name}
      images={images.data}
    />
  );
}

function ImagesView({
  productId,
  productName,
  images,
}: {
  productId: number;
  productName: string;
  images: GalleryImage[];
}) {
  const deleteImage = useDeleteImage();
  const [toDelete, setToDelete] = useState<GalleryImage | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const opener = useRef<HTMLElement | null>(null);

  // Back to the Delete button; when it is gone (the image was deleted), to the list heading
  const returnFocus = () =>
    opener.current?.isConnected ? opener.current : heading.current;

  function confirmDelete() {
    if (!toDelete) return;
    deleteImage.mutate(
      { productId, imageId: toDelete.id },
      {
        onSuccess: () => toast.success("Usunięto zdjęcie."),
        onError: (error) => toast.error(errorMessage(error)),
        onSettled: () => setToDelete(null),
      },
    );
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6 px-4 py-8">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold">Zdjęcia: {productName}</h1>
        <p className="text-muted-foreground">
          Klient widzi zdjęcie dopiero po dodaniu go do slidera.
        </p>
        <div className="flex flex-wrap gap-3">
          <Button
            variant="outline"
            render={<Link href={`/manage/products/${productId}/slider`} />}
            nativeButton={false}
          >
            Ułóż slider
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

      <ImageUploadForm productId={productId} count={images.length} />

      <section aria-labelledby="images-heading" className="flex flex-col gap-4">
        <h2
          id="images-heading"
          ref={heading}
          tabIndex={-1} // focus target after a delete, not a Tab stop
          className="text-xl font-semibold outline-none"
        >
          Wgrane zdjęcia
        </h2>
        {images.length === 0 ? (
          <p className="text-muted-foreground">
            Ten produkt nie ma jeszcze zdjęć.
          </p>
        ) : (
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {images.map((image, index) => (
              <ImageCard
                key={image.id}
                productId={productId}
                image={image}
                position={index + 1}
                onDelete={(target, trigger) => {
                  opener.current = trigger;
                  setToDelete(target);
                }}
              />
            ))}
          </ul>
        )}
      </section>

      <AlertDialog
        open={toDelete !== null}
        onOpenChange={(open) => {
          if (!open) setToDelete(null);
        }}
      >
        <AlertDialogContent finalFocus={returnFocus}>
          <AlertDialogHeader>
            <AlertDialogTitle>Usunąć zdjęcie?</AlertDialogTitle>
            <AlertDialogDescription>
              Zdjęcie zniknie też ze slidera produktu. Tej operacji nie można
              cofnąć.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Anuluj</AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              disabled={deleteImage.isPending}
              onClick={confirmDelete}
            >
              {deleteImage.isPending && <Spinner data-icon="inline-start" />}
              Usuń zdjęcie
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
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
