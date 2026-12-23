"use client";

import { useState } from "react";

import {
  AlertCircle,
  Loader2,
  RefreshCw,
  Sparkles,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { useSearch } from "@/hooks/use-search";
import type { SearchUrlState } from "@/lib/search-params";
import { SearchInsights } from "./search-insights";

type SearchInsightsPanelProps = {
  state: SearchUrlState;
};

export function SearchInsightsPanel({
  state,
}: SearchInsightsPanelProps) {
  const [enabled, setEnabled] = useState(false);

  return (
    <section
      aria-labelledby="ai-insights-heading"
      className="space-y-4 rounded-xl border border-border bg-card p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <Sparkles
              aria-hidden="true"
              className="size-5"
            />
          </div>

          <div>
            <h2
              id="ai-insights-heading"
              className="font-semibold"
            >
              AI search insights
            </h2>

            <p className="text-xs text-muted-foreground">
              Understand your search intent and preferences.
            </p>
          </div>
        </div>

        <Button
          variant="outline"
          size="sm"
          aria-pressed={enabled}
          onClick={() => setEnabled((value) => !value)}
        >
          {enabled
            ? "Hide insights"
            : "Generate insights"}
        </Button>
      </div>

      {enabled && <InsightsRequest state={state} />}
    </section>
  );
}

function InsightsRequest({
  state,
}: SearchInsightsPanelProps) {
  const {
    data,
    isPending,
    isFetching,
    isError,
    refetch,
  } = useSearch(
    {
      ...state,
      page: 1,
      page_size: 1,
      sort_by: "relevance",
      currency: "INR",
      enrich: true,
    },
    { insights: true }
  );

  if (isPending || isFetching) {
    return (
      <div
        role="status"
        className="flex items-center gap-3 rounded-lg bg-muted/50 p-4"
      >
        <Loader2
          aria-hidden="true"
          className="size-5 shrink-0 animate-spin text-primary"
        />

        <p className="text-sm text-muted-foreground">
          Analyzing your search...
        </p>
      </div>
    );
  }

  if (
    isError ||
    !data?.query_understanding ||
    data.query_understanding.intent === "unknown"
  ) {
    return (
      <div
        role="status"
        className="flex flex-wrap items-start gap-3 rounded-lg border border-border p-4"
      >
        <AlertCircle
          aria-hidden="true"
          className="mt-0.5 size-5 shrink-0 text-muted-foreground"
        />

        <div className="min-w-0 flex-1 space-y-1">
          <p className="text-sm font-medium">
            AI insights unavailable
          </p>

          <p className="text-xs text-muted-foreground">
            Your product results are still available.
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => refetch()}
        >
          <RefreshCw className="size-4" />
          Try again
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <SearchInsights data={data} />

      <p className="text-xs text-muted-foreground">
        Insights are informational. Extracted filters
        are not applied automatically.
      </p>
    </div>
  );
}