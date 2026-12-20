"use client";

import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import type { SearchMode, SearchSort } from "@/types";
import { useSearch } from "@/hooks/use-search";
import {
  buildSearchHref,
  type SearchUrlState,
} from "@/lib/search-params";
import { SearchBar } from "./search-bar";
import { SearchModeSelector } from "./search-mode-selector";
import { SortSelector } from "./sort-selector";
import { ProductCollection } from "@/components/products/product-collection";
import { formatNumber, formatLatency } from "@/lib/format";

type SearchPageContentProps = {
  state: SearchUrlState;
};

export function SearchPageContent({
  state,
}: SearchPageContentProps) {
  const router = useRouter();

  const { q: query, mode, sort_by } = state;

  const { data, isPending, isError, refetch } = useSearch({
    ...state,
    page_size: 20,
    currency: "INR",
    enrich: false,
  });

  // Preserve existing filters and reset pagination.
  function updateSearch(updates: Partial<SearchUrlState>) {
    router.push(
      buildSearchHref({
        ...state,
        ...updates,
        page: 1,
      }),
      { scroll: false }
    );
  }

  function handleModeChange(nextMode: SearchMode) {
    if (nextMode === mode) return;

    updateSearch({ mode: nextMode });
  }

  function handleSortChange(nextSort: SearchSort) {
    if (nextSort === sort_by) return;

    updateSearch({ sort_by: nextSort });
  }

  return (
    <div className="page-container space-y-8 py-8 sm:py-10">
      {/* Search controls */}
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
          {/* Results summary and sorting */}
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0 space-y-2">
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

            <SortSelector
              value={sort_by}
              onChange={handleSortChange}
            />
          </div>

          {/* Product results */}
          <ProductCollection
            products={data?.results}
            isPending={isPending}
            isError={isError}
            onRetry={() => refetch()}
            loadingCount={10}
            emptyMessage="Try using different keywords or adjusting your filters."
            errorMessage="We couldn't complete your search. Please try again."
          />
        </section>
      ) : (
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