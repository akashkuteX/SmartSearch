import type { Product } from "@/types";
import { ProductCard } from "./product-card";

interface ProductGridProps {
  products: readonly Product[];
  gridClassName?: string;
}

export function ProductGrid({
  products,
  gridClassName,
}: ProductGridProps) {
  return (
    <div
      className={
        gridClassName ??
        "grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-5"
      }
    >
      {products.map((product) => (
        <ProductCard
          key={product.product_id}
          product={product}
        />
      ))}
    </div>
  );
}