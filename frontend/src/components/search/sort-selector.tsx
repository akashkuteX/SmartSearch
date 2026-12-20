"use client";

import type { SearchSort } from "@/types";

const sortOptions = [
  { value: "relevance", label: "Relevance" },
  { value: "price_asc", label: "Price: Low to high" },
  { value: "price_desc", label: "Price: High to low" },
  { value: "rating", label: "Highest rated" },
] as const;

type SortSelectorProps = {
  value: SearchSort;
  onChange: (value: SearchSort) => void;
};

export function SortSelector({
  value,
  onChange,
}: SortSelectorProps) {
  return (
    <label className="flex items-center gap-2 text-sm font-medium">
      <span className="shrink-0 text-muted-foreground">
        Sort by:
      </span>

      <select
        value={value}
        onChange={(event) =>
          onChange(event.target.value as SearchSort)
        }
        className="min-h-11 min-w-0 rounded-lg border border-input bg-card px-3 text-sm text-foreground focus-visible:outline-2 focus-visible:outline-ring"
      >
        {sortOptions.map((option) => (
          <option
            key={option.value}
            value={option.value}
          >
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}