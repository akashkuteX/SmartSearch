import { AlertTriangle, Sparkles } from "lucide-react";
import type { SearchResponse } from "@/types";
import { formatPrice } from "@/lib/format";

interface SearchInsightsProps {
  data: SearchResponse;
}

export function SearchInsights({
  data,
}: SearchInsightsProps) {
  const understanding = data.query_understanding;
  const filters = understanding?.filters;
  const currency = filters?.currency ?? "INR";

  if (!understanding && !data.degraded) {
    return null;
  }

  return (
    <div className="space-y-3">
      {/* Graceful degradation */}
      {data.degraded && (
        <div
          role="status"
          className="flex items-start gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-4"
        >
          <AlertTriangle className="mt-0.5 size-5 shrink-0 text-amber-500" />

          <div className="space-y-1">
            <p className="text-sm font-medium">
              Limited search capabilities
            </p>

            <p className="text-sm text-muted-foreground">
              Some search capabilities are temporarily
              unavailable. Available results are shown below.
            </p>
          </div>
        </div>
      )}

      {/* Query understanding */}
      {understanding && (
        <div className="rounded-xl border border-primary/20 bg-primary/5 p-4 sm:p-5">
          <div className="flex items-start gap-3">
            <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <Sparkles className="size-5" />
            </div>

            <div className="min-w-0 flex-1 space-y-3">
              <h2 className="font-semibold">
                AI search insights
              </h2>

              {understanding.rewritten_query !==
                understanding.original_query && (
                <p className="break-words text-sm text-muted-foreground">
                  Interpreted your search as{" "}
                  <span className="font-medium text-foreground">
                    {understanding.rewritten_query}
                  </span>
                </p>
              )}

              <div className="flex flex-wrap gap-2">
                <InsightTag
                  label="Intent"
                  value={String(understanding.intent).replace(
                    /_/g,
                    " "
                  )}
                />

                {understanding.product_type && (
                  <InsightTag
                    label="Product"
                    value={understanding.product_type}
                  />
                )}

                {filters?.brand && (
                  <InsightTag
                    label="Brand"
                    value={filters.brand}
                  />
                )}

                {filters?.category && (
                  <InsightTag
                    label="Category"
                    value={filters.category}
                  />
                )}

                {filters?.min_price != null && (
                  <InsightTag
                    label="Minimum price"
                    value={formatPrice(
                      filters.min_price,
                      currency
                    )}
                  />
                )}

                {filters?.max_price != null && (
                  <InsightTag
                    label="Maximum price"
                    value={formatPrice(
                      filters.max_price,
                      currency
                    )}
                  />
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function InsightTag({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <span className="break-words rounded-lg border border-primary/15 bg-card px-3 py-1.5 text-xs">
      <span className="text-muted-foreground">
        {label}:{" "}
      </span>

      <span className="font-medium text-foreground">
        {value}
      </span>
    </span>
  );
}