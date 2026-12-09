/** An image of a product as the API returns it (`/products/{id}/images`, `/slider`). */
export type GalleryImage = {
  id: number;
  url: string;
  thumbnail_url: string;
  width: number;
  height: number;
  description: string;
};

/** The same limit as the API (MAX_IMAGES_PER_PRODUCT). */
export const MAX_IMAGES_PER_PRODUCT = 20;
/** The same limit as the API (processing.MAX_UPLOAD_BYTES). */
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const IMAGE_ACCEPT = "image/jpeg,image/png,image/webp";
export const DESCRIPTION_MAX_LENGTH = 10_000;

/** `GET` and `PUT /products/{id}/slider`: the images of the active slider, in order. */
export type Slider = { items: GalleryImage[] };
