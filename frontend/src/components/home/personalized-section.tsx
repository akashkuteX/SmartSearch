"use client";

import { Sparkles } from "lucide-react";
import { usePersonalized } from "@/hooks/use-recommendations";
import { ProductGrid } from "@/components/products/product-grid";
import { Button } from "@/components/ui/button";

export function PersonalizedSection() {
  const { data, isPending, isError, refetch } = usePersonalized(10);

  const products = data?.results ?? [];
  const isPersonalized = data?.strategy === "personalized";

  return (
    <section
      aria-labelledby="personalized-heading"
      aria-busy={isPending}
      className="page-container pb-10 sm:pb-14"
    >
      {/* Section heading adapts to the backend strategy */}
      <div className="mb-6 flex items-center gap-3">
        <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-secondary text-secondary-foreground">
          <Sparkles
            aria-hidden="true"
            className="size-5"
          />
        </div>

        <div>
          <h2
            id="personalized-heading"
            className="text-xl font-semibold tracking-tight sm:text-2xl"
          >
            {isPersonalized
              ? "Recommended for you"
              : "Popular products"}
          </h2>

          <p className="text-sm text-muted-foreground">
            {isPersonalized
              ? "Discover products based on your interests."
              : "Explore popular products from our catalog."}
          </p>
        </div>
      </div>

      {isPending ? (
        <div
          role="status"
          className="rounded-xl border border-border bg-card p-8 text-center text-sm text-muted-foreground"
        >
          Loading recommendations...
        </div>
      ) : isError && !data ? (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-border bg-card p-8 text-center">
          <p className="text-sm text-muted-foreground">
            Unable to load recommendations.
          </p>

          <Button
            variant="outline"
            onClick={() => refetch()}
          >
            Try again
          </Button>
        </div>
      ) : products.length === 0 ? (
        <div className="rounded-xl border border-border bg-card p-8 text-center text-sm text-muted-foreground">
          No recommendations available yet.
        </div>
      ) : (
        <ProductGrid products={products} />
      )}
    </section>
  );
}