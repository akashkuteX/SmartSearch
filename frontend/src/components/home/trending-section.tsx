"use client";

import { TrendingUp } from "lucide-react";
import { useTrending } from "@/hooks/use-recommendations";
import { ProductGrid } from "@/components/products/product-grid";
import { Button } from "@/components/ui/button";

export function TrendingSection() {
  const { data, isPending, isError, refetch } = useTrending(10);

  const products = data?.results ?? [];

  return (
    <section
      aria-labelledby="trending-heading"
      aria-busy={isPending}
      className="page-container pb-10 sm:pb-14"
    >
      {/* Section heading */}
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

      {/* Loading state */}
      {isPending ? (
        <div
          role="status"
          className="rounded-xl border border-border bg-card p-8 text-center text-sm text-muted-foreground"
        >
          Loading trending products...
        </div>
      ) : isError && !data ? (
        /* Error state */
        <div className="flex flex-col items-center gap-3 rounded-xl border border-border bg-card p-8 text-center">
          <p className="text-sm text-muted-foreground">
            Unable to load trending products.
          </p>

          <Button
            variant="outline"
            onClick={() => refetch()}
          >
            Try again
          </Button>
        </div>
      ) : products.length === 0 ? (
        /* Empty state */
        <div className="rounded-xl border border-border bg-card p-8 text-center text-sm text-muted-foreground">
          No trending products available yet.
        </div>
      ) : (
        <ProductGrid products={products} />
      )}
    </section>
  );
}