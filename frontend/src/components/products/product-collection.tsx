"use client";

import {
  AlertCircle,
  PackageSearch,
  RefreshCw,
} from "lucide-react";
import type { Product } from "@/types";
import { Button } from "@/components/ui/button";
import { ProductGrid } from "./product-grid";
import { ProductGridSkeleton } from "./product-grid-skeleton";

type ProductCollectionProps = {
  products?: readonly Product[];
  isPending: boolean;
  isError: boolean;
  onRetry: () => void;
  loadingCount?: number;
  gridClassName?: string;
  emptyMessage?: string;
  errorMessage?: string;
};

export function ProductCollection({
  products,
  isPending,
  isError,
  onRetry,
  loadingCount = 5,
  gridClassName,
  emptyMessage = "There are no products to display right now.",
  errorMessage = "Something went wrong while retrieving products.",
}: ProductCollectionProps) {
  if (isPending) {
    return (
      <ProductGridSkeleton
        count={loadingCount}
        gridClassName={gridClassName}
      />
    );
  }

  if (isError && !products) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center gap-3 rounded-xl border border-border bg-card p-8 text-center sm:p-12"
      >
        <AlertCircle className="size-8 text-destructive" />

        <h3 className="font-semibold">
          Unable to load products
        </h3>

        <p className="text-sm text-muted-foreground">
          {errorMessage}
        </p>

        <Button variant="outline" onClick={onRetry}>
          <RefreshCw className="size-4" />
          Try again
        </Button>
      </div>
    );
  }

  if (!products?.length) {
    return (
      <div className="flex flex-col items-center gap-3 rounded-xl border border-border bg-card p-8 text-center sm:p-12">
        <PackageSearch className="size-8 text-muted-foreground" />

        <h3 className="font-semibold">
          No products found
        </h3>

        <p className="text-sm text-muted-foreground">
          {emptyMessage}
        </p>
      </div>
    );
  }

  return (
    <ProductGrid
      products={products}
      gridClassName={gridClassName}
    />
  );
}