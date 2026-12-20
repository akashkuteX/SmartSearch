"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import type { SearchUrlState } from "@/lib/search-params";

type SearchFiltersProps = {
  state: SearchUrlState;
  onApply: (updates: Partial<SearchUrlState>) => void;
};

const fieldClass =
  "min-h-11 w-full min-w-0 rounded-lg border border-input bg-card px-3 text-sm text-foreground focus-visible:outline-2 focus-visible:outline-ring";

export function SearchFilters({
  state,
  onApply,
}: SearchFiltersProps) {
  const [minPrice, setMinPrice] = useState(
    state.min_price?.toString() ?? ""
  );
  const [maxPrice, setMaxPrice] = useState(
    state.max_price?.toString() ?? ""
  );
  const [brand, setBrand] = useState(state.brand ?? "");
  const [rating, setRating] = useState(
    state.min_rating?.toString() ?? ""
  );
  const [inStock, setInStock] = useState(state.in_stock);
  const [error, setError] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const min = minPrice === "" ? undefined : Number(minPrice);
    const max = maxPrice === "" ? undefined : Number(maxPrice);

    if (
      (min !== undefined && (!Number.isFinite(min) || min < 0)) ||
      (max !== undefined && (!Number.isFinite(max) || max < 0))
    ) {
      setError("Enter valid, non-negative prices.");
      return;
    }

    if (
      min !== undefined &&
      max !== undefined &&
      min > max
    ) {
      setError("Minimum price cannot exceed maximum price.");
      return;
    }

    setError("");

    onApply({
      min_price: min,
      max_price: max,
      brand: brand.trim() || undefined,
      min_rating: rating === "" ? undefined : Number(rating),
      in_stock: inStock,
    });
  }

  function handleReset() {
    setMinPrice("");
    setMaxPrice("");
    setBrand("");
    setRating("");
    setInStock(false);
    setError("");

    onApply({
      min_price: undefined,
      max_price: undefined,
      brand: undefined,
      category_id: undefined,
      min_rating: undefined,
      in_stock: false,
    });
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-6"
    >
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Filters</h2>

        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={handleReset}
        >
          Reset
        </Button>
      </div>

      {/* Price range */}
      <fieldset className="space-y-3">
        <legend className="text-sm font-semibold">
          Price range (₹)
        </legend>

        <div className="grid grid-cols-2 gap-2">
          <label className="space-y-1">
            <span className="text-xs text-muted-foreground">
              Min
            </span>
            <input
              type="number"
              min={0}
              step="any"
              value={minPrice}
              onChange={(event) =>
                setMinPrice(event.target.value)
              }
              placeholder="0"
              className={fieldClass}
            />
          </label>

          <label className="space-y-1">
            <span className="text-xs text-muted-foreground">
              Max
            </span>
            <input
              type="number"
              min={0}
              step="any"
              value={maxPrice}
              onChange={(event) =>
                setMaxPrice(event.target.value)
              }
              placeholder="Any"
              className={fieldClass}
            />
          </label>
        </div>
      </fieldset>

      {/* Brand */}
      <label className="block space-y-2 border-t pt-5">
        <span className="text-sm font-semibold">
          Brand
        </span>

        <input
          type="text"
          value={brand}
          maxLength={150}
          onChange={(event) => setBrand(event.target.value)}
          placeholder="Enter brand"
          className={fieldClass}
        />
      </label>

      {/* Minimum rating */}
      <label className="block space-y-2 border-t pt-5">
        <span className="text-sm font-semibold">
          Minimum rating
        </span>

        <input
          type="number"
          min={0}
          max={5}
          step="any"
          value={rating}
          onChange={(event) => setRating(event.target.value)}
          placeholder="Any rating"
          className={fieldClass}
        />
      </label>

      {/* Availability */}
      <div className="space-y-3 border-t pt-5">
        <h3 className="text-sm font-semibold">
          Availability
        </h3>

        <label className="flex min-h-11 cursor-pointer items-center gap-3 text-sm">
          <input
            type="checkbox"
            checked={inStock}
            onChange={(event) =>
              setInStock(event.target.checked)
            }
            className="size-4 accent-primary"
          />
          In stock only
        </label>
      </div>

      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}

      <Button type="submit" className="h-11 w-full">
        Apply filters
      </Button>
    </form>
  );
}