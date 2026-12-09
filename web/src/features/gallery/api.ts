import { api } from "@/shared/api/client";

import type { GalleryImage, Slider } from "./types";

export const galleryApi = {
  /** The photo base of a product (managers only), oldest first. */
  images: (productId: number) =>
    api.get<GalleryImage[]>(`/products/${productId}/images`),
  /** One file at a time. An empty description is not sent (the API defaults to ""). */
  upload: (productId: number, file: File, description: string) => {
    const form = new FormData();
    form.append("file", file);
    if (description) {
      form.append("description", description);
    }
    return api.upload<GalleryImage>(`/products/${productId}/images`, form);
  },
  updateDescription: (
    productId: number,
    imageId: number,
    description: string,
  ) =>
    api.patch<GalleryImage>(`/products/${productId}/images/${imageId}`, {
      description,
    }),
  remove: (productId: number, imageId: number) =>
    api.delete(`/products/${productId}/images/${imageId}`),
  /** Public for every product the user can see. */
  slider: (productId: number) =>
    api.get<Slider>(`/products/${productId}/slider`),
  /** Replaces the whole slider: the order of `imageIds` is the order shown. */
  setSlider: (productId: number, imageIds: number[]) =>
    api.put<Slider>(`/products/${productId}/slider`, { image_ids: imageIds }),
};
