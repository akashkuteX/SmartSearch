"use client";

import { Search } from "lucide-react";
import { useSearch } from "@/hooks/use-search";
import { SearchBar } from "./search-bar";
import { ProductCollection } from "@/components/products/product-collection";
import { formatNumber, formatLatency } from "@/lib/format";

type SearchPageContentProps = {
  query: string;
};



export function SearchPageContent({
  query,
}: SearchPageContentProps) {
  const { data, isPending, isError, refetch } = useSearch({
    q: query,
    mode: "hybrid",
    page: 1,
    page_size: 20,
    currency: "INR",
    enrich: false,
  });


  return (
    <div className="page-container space-y-8 py-8 sm:py-10">
      {/* Search input */}
      <div className="mx-auto max-w-3xl">
        <SearchBar
          key={query}
          initialQuery={query}
        />
      </div>

      {query ? (
        <section
          aria-labelledby="search-heading"
          aria-busy={isPending}
          className="space-y-6"
        >
          {/* Result summary */}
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

          {/* Live search results */}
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
          <Search className="size-12 text-muted-foreground" />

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