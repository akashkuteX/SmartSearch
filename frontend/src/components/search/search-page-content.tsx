"use client";

import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import type { SearchMode } from "@/types";
import { useSearch } from "@/hooks/use-search";
import { SearchBar } from "./search-bar";
import { SearchModeSelector } from "./search-mode-selector";
import { ProductCollection } from "@/components/products/product-collection";
import { formatNumber, formatLatency } from "@/lib/format";

type SearchPageContentProps = {
  query: string;
  mode: SearchMode;
};

export function SearchPageContent({
  query,
  mode,
}: SearchPageContentProps) {
  const router = useRouter();

  const { data, isPending, isError, refetch } = useSearch({
    q: query,
    mode,
    page: 1,
    page_size: 20,
    currency: "INR",
    enrich: false,
  });

  // Update the URL when the user changes the search mode.
  function handleModeChange(nextMode: SearchMode) {
    if (nextMode === mode) return;

    const params = new URLSearchParams({
      q: query,
      mode: nextMode,
    });

    router.push(`/search?${params.toString()}`);
  }

  return (
    <div className="page-container space-y-8 py-8 sm:py-10">
      {/* Search bar and mode selection */}
      <div className="mx-auto max-w-3xl space-y-4">
        <SearchBar
          key={query}
          initialQuery={query}
          mode={mode}
        />

        {query && (
          <SearchModeSelector
            mode={mode}
            onChange={handleModeChange}
          />
        )}
      </div>

      {query ? (
        <section
          aria-labelledby="search-heading"
          aria-busy={isPending}
          className="space-y-6"
        >
          {/* Search result summary */}
          <div className="space-y-2">
            <h1
              id="search-heading"
              className="break-words text-2xl font-bold tracking-tight sm:text-3xl"
            >
              Results for &quot;{query}&quot;
            </h1>

            {data && (
              <p className="text-sm text-muted-foreground">
                {formatNumber(data.total)} results
                {" · "}
                {formatLatency(data.took_ms)}
              </p>
            )}
          </div>

          {/* Product results and reusable UI states */}
          <ProductCollection
            products={data?.results}
            isPending={isPending}
            isError={isError}
            onRetry={() => refetch()}
            loadingCount={10}
            emptyMessage="Try using different keywords or a broader product description."
            errorMessage="We couldn't complete your search. Please try again."
          />
        </section>
      ) : (
        /* Explore page without a search query */
        <div className="flex flex-col items-center gap-3 py-16 text-center">
          <Search
            aria-hidden="true"
            className="size-12 text-muted-foreground"
          />

          <h1 className="text-2xl font-semibold tracking-tight">
            Explore products
          </h1>

          <p className="max-w-md text-sm text-muted-foreground">
            Enter a product name or describe what you are
            looking for to get started.
          </p>
        </div>
      )}
    </div>
  );
}