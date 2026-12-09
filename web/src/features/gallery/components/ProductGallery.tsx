"use client";

import { useSlider } from "../hooks";
import { ProductSlider } from "./ProductSlider";

/**
 * The slider of a product's page. The gallery is a bonus to the product, not its core: while
 * it loads, when it fails or when the slider is empty, the section is simply not there.
 */
export function ProductGallery({
  productId,
  productName,
}: {
  productId: number;
  productName: string;
}) {
  const { data } = useSlider(productId);

  if (!data || data.items.length === 0) return null;
  return <ProductSlider images={data.items} productName={productName} />;
}
