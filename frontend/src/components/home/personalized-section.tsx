"use client";

import { Sparkles } from "lucide-react";
import { usePersonalized } from "@/hooks/use-recommendations";
import { ProductCollection } from "@/components/products/product-collection";

export function PersonalizedSection() {
  const { data, isPending, isError, refetch } =
    usePersonalized(10);

  const isPersonalized = data?.strategy === "personalized";

  return (
    <section
      aria-labelledby="personalized-heading"
      aria-busy={isPending}
      className="page-container pb-10 sm:pb-14"
    >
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

      <ProductCollection
        products={data?.results}
        isPending={isPending}
        isError={isError}
        onRetry={() => refetch()}
        loadingCount={10}
        emptyMessage="No recommendations available yet."
        errorMessage="We couldn't retrieve your recommendations."
      />
    </section>
  );
}