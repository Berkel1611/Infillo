import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { catalogKeys } from "@/features/catalog/hooks";

import { galleryApi } from "./api";

// Nested under ["products"] like the catalog keys, so one invalidation of that prefix
// refreshes images, sliders, lists (their thumbnails) and details together
export const galleryKeys = {
  images: (productId: number) => ["products", "images", productId] as const,
  slider: (productId: number) => ["products", "slider", productId] as const,
};

// --- queries ---

/** The photo base: managers only. `productId` null (a malformed address) means "do not ask". */
export function useProductImages(productId: number | null) {
  return useQuery({
    queryKey: galleryKeys.images(productId ?? 0),
    queryFn: () => galleryApi.images(productId as number),
    enabled: productId !== null,
  });
}

export function useSlider(productId: number | null) {
  return useQuery({
    queryKey: galleryKeys.slider(productId ?? 0),
    queryFn: () => galleryApi.slider(productId as number),
    enabled: productId !== null,
  });
}

// --- mutations ---

// Every change can touch the slider (a deleted image leaves it) and the thumbnails of the
// lists, so after any of them the whole ["products"] prefix is refreshed. onSettled, not
// onSuccess: after an error (say, a 404 for an image someone else deleted) the data is stale.
function useRefreshProducts() {
  const queryClient = useQueryClient();
  return () =>
    queryClient.invalidateQueries({ queryKey: catalogKeys.products });
}

export function useUploadImage() {
  const refresh = useRefreshProducts();
  return useMutation({
    mutationFn: ({
      productId,
      file,
      description,
    }: {
      productId: number;
      file: File;
      description: string;
    }) => galleryApi.upload(productId, file, description),
    onSettled: refresh,
  });
}

export function useUpdateImage() {
  const refresh = useRefreshProducts();
  return useMutation({
    mutationFn: ({
      productId,
      imageId,
      description,
    }: {
      productId: number;
      imageId: number;
      description: string;
    }) => galleryApi.updateDescription(productId, imageId, description),
    onSettled: refresh,
  });
}

export function useDeleteImage() {
  const refresh = useRefreshProducts();
  return useMutation({
    mutationFn: ({
      productId,
      imageId,
    }: {
      productId: number;
      imageId: number;
    }) => galleryApi.remove(productId, imageId),
    onSettled: refresh,
  });
}

export function useSetSlider() {
  const refresh = useRefreshProducts();
  return useMutation({
    mutationFn: ({
      productId,
      imageIds,
    }: {
      productId: number;
      imageIds: number[];
    }) => galleryApi.setSlider(productId, imageIds),
    onSettled: refresh,
  });
}
