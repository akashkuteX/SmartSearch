"use client";

import { TrendingUp } from "lucide-react";
import { useTrending } from "@/hooks/use-recommendations";
import { ProductCollection } from "@/components/products/product-collection";

export function TrendingSection() {
  const { data, isPending, isError, refetch } = useTrending(10);

  return (
    <section
      aria-labelledby="trending-heading"
      aria-busy={isPending}
      className="page-container pb-10 sm:pb-14"
    >
      <div className="mb-6 flex items-center gap-3">
        <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-secondary text-secondary-foreground">
          <TrendingUp
            aria-hidden="true"
            className="size-5"
          />
        </div>

        <div>
          <h2
            id="trending-heading"
            className="text-xl font-semibold tracking-tight sm:text-2xl"
          >
            Trending products
          </h2>

          <p className="text-sm text-muted-foreground">
            Discover what shoppers are exploring right now.
          </p>
        </div>
      </div>

      <ProductCollection
        products={data?.results}
        isPending={isPending}
        isError={isError}
        onRetry={() => refetch()}
        loadingCount={5}
        emptyMessage="No trending products available yet."
        errorMessage="We couldn't retrieve trending products."
      />
    </section>
  );
}