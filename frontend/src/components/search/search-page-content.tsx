"use client";

import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import type { SearchMode, SearchSort } from "@/types";
import { useSearch } from "@/hooks/use-search";
import { buildSearchHref, type SearchUrlState } from "@/lib/search-params";
import { SearchBar } from "./search-bar";
import { SearchModeSelector } from "./search-mode-selector";
import { SortSelector } from "./sort-selector";
import { SearchFilters } from "./search-filters";
import { MobileFilters } from "./mobile-filters";
import { SearchPagination } from "./search-pagination";
import { ProductCollection } from "@/components/products/product-collection";
import { formatNumber, formatLatency } from "@/lib/format";
import { SearchInsights } from "./search-insights";
import { SearchInsightsPanel } from "./search-insights-pannel";

type SearchPageContentProps = {
  state: SearchUrlState;
};

export function SearchPageContent({ state }: SearchPageContentProps) {
  const router = useRouter();

  const { q: query, mode, sort_by, page } = state;

  const { data, isPending, isError, refetch } = useSearch({
    ...state,
    page_size: 20,
    currency: "INR",
    enrich: false,
  });

  function updateSearch(updates: Partial<SearchUrlState>) {
    router.push(
      buildSearchHref({
        ...state,
        ...updates,
        page: 1,
      }),
      { scroll: false },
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

  function handlePageChange(nextPage: number) {
    router.push(
      buildSearchHref({
        ...state,
        page: nextPage,
      }),
      { scroll: true },
    );
  }

  return (
    <div className="page-container space-y-8 py-8 sm:py-10">
      {/* Search controls */}
      <div className="mx-auto max-w-3xl space-y-4">
        <SearchBar key={query} initialQuery={query} mode={mode} />

        {query && (
          <SearchModeSelector mode={mode} onChange={handleModeChange} />
        )}
      </div>

      {query ? (
        <div className="grid gap-6 lg:grid-cols-[240px_minmax(0,1fr)] xl:gap-8">
          {/* Desktop filter sidebar */}
          <aside className="hidden lg:block">
            <div className="sticky top-24 max-h-[calc(100dvh-7rem)] overflow-y-auto rounded-xl border border-border bg-card p-4">
              <SearchFilters
                key={JSON.stringify(state)}
                state={state}
                onApply={updateSearch}
              />
            </div>
          </aside>

          {/* Search results */}
          <section
            aria-labelledby="search-heading"
            aria-busy={isPending}
            className="min-w-0 space-y-6"
          >
            <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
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

              <div className="flex flex-wrap items-center gap-3">
                <MobileFilters state={state} onApply={updateSearch} />

                <SortSelector value={sort_by} onChange={handleSortChange} />
              </div>
            </div>
            {data?.degraded && <SearchInsights data={data} />}

            {data && !isError && (
              <SearchInsightsPanel
                key={JSON.stringify({
                  ...state,
                  page: 1,
                  sort_by: "relevance",
                })}
                state={state}
              />
            )}
            <ProductCollection
              products={data?.results}
              isPending={isPending}
              isError={isError}
              onRetry={() => refetch()}
              loadingCount={12}
              gridClassName="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 xl:grid-cols-4"
              emptyMessage="Try different keywords or adjusting your filters."
              errorMessage="We couldn't complete your search. Please try again."
            />

            {data && (
              <SearchPagination
                page={page}
                totalPages={data.total_pages}
                onChange={handlePageChange}
              />
            )}
          </section>
        </div>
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
            Enter a product name or describe what you are looking for to get
            started.
          </p>
        </div>
      )}
    </div>
  );
}
