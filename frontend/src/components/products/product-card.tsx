"use client";

import { useRef } from "react";
import Link from "next/link";
import { Star } from "lucide-react";

import type { Product } from "@/types";
import { formatPrice, formatRating } from "@/lib/format";
import { useInteraction } from "@/hooks/use-interaction";
import { useUserId } from "@/providers/user-provider";
import { ProductImage } from "./product-image";

type ProductCardProps = {
  product: Product;
};

export function ProductCard({ product }: ProductCardProps) {
  const userId = useUserId();
  const { mutate: recordInteraction } = useInteraction();

  const lastClick = useRef(0);

  const inStock = product.stock > 0;

  function handleProductClick() {
    if (!userId) return;

    const now = Date.now();

    // Suppress accidental rapid duplicate clicks.
    if (now - lastClick.current < 750) {
      return;
    }

    lastClick.current = now;

    recordInteraction({
      productId: product.product_id,
      eventType: "click",
    });
  }

  return (
    <Link
      href={`/products/${product.product_id}`}
      onClick={handleProductClick}
      onAuxClick={(event) => {
        if (event.button === 1) {
          handleProductClick();
        }
      }}
      className="group flex h-full min-w-0 flex-col overflow-hidden rounded-xl border border-border bg-card text-card-foreground transition-all hover:border-primary/40 hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
    >
      <ProductImage key={product.image_url} imageUrl={product.image_url} />

      <div className="flex flex-1 flex-col gap-2 p-4">
        {product.brand &&
          !["unknown", "n/a"].includes(product.brand.trim().toLowerCase()) && (
            <p className="truncate text-xs font-medium text-muted-foreground">
              {product.brand}
            </p>
          )}

        <h3 className="line-clamp-2 min-h-10 text-sm font-semibold leading-5 group-hover:text-primary">
          {product.title}
        </h3>

        <div className="flex items-center gap-1.5 text-xs">
          {product.rating != null ? (
            <>
              <Star
                aria-hidden="true"
                className="size-4 fill-amber-400 text-amber-500"
              />

              <span>{formatRating(product.rating)}</span>
            </>
          ) : (
            <span className="text-muted-foreground">Not rated</span>
          )}
        </div>

        <div className="mt-auto space-y-1 pt-2">
          <p className="text-lg font-bold tracking-tight sm:text-xl">
            {formatPrice(product.price, product.currency)}
          </p>

          <p
            className={
              inStock
                ? "text-xs font-medium text-emerald-700 dark:text-emerald-400"
                : "text-xs font-medium text-destructive"
            }
          >
            {inStock ? "In stock" : "Out of stock"}
          </p>
        </div>
      </div>
    </Link>
  );
}
