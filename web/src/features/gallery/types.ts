/** An image of a product as the API returns it (`/products/{id}/images`, `/slider`). */
export type GalleryImage = {
  id: number;
  url: string;
  thumbnail_url: string;
  width: number;
  height: number;
  description: string;
};
