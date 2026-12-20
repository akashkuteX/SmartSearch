import type { SearchMode, SearchSort } from "@/types";

type RawSearchParams = Record<
  string,
  string | string[] | undefined
>;

export type SearchUrlState = {
  q: string;
  mode: SearchMode;
  sort_by: SearchSort;
  page: number;
  min_price?: number;
  max_price?: number;
  brand?: string;
  category_id?: string;
  min_rating?: number;
  in_stock: boolean;
};

function first(value: string | string[] | undefined) {
  return Array.isArray(value) ? value[0] : value;
}

function readNumber(
  value: string | undefined,
  min: number,
  max = Infinity
): number | undefined {
  if (!value || !/^\d+(\.\d+)?$/.test(value)) {
    return undefined;
  }

  const number = Number(value);

  return Number.isFinite(number) &&
    number >= min &&
    number <= max
    ? number
    : undefined;
}

function isUuid(value: string): boolean {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(
    value
  );
}

export function parseSearchParams(
  params: RawSearchParams
): SearchUrlState {
  const q = (first(params.q) ?? "").trim().slice(0, 300);

  const rawMode = first(params.mode);

  const mode: SearchMode =
    rawMode === "keyword" || rawMode === "semantic"
      ? rawMode
      : "hybrid";

  const rawSort = first(params.sort_by);

  const sort_by: SearchSort =
    rawSort === "price_asc" ||
    rawSort === "price_desc" ||
    rawSort === "rating"
      ? rawSort
      : "relevance";

  const rawPage = readNumber(
    first(params.page),
    1,
    Number.MAX_SAFE_INTEGER
  );

  const page =
    rawPage !== undefined && Number.isInteger(rawPage)
      ? rawPage
      : 1;

  let min_price = readNumber(first(params.min_price), 0);
  let max_price = readNumber(first(params.max_price), 0);

  // Ignore an invalid price range.
  if (
    min_price !== undefined &&
    max_price !== undefined &&
    min_price > max_price
  ) {
    min_price = undefined;
    max_price = undefined;
  }

  const brand = first(params.brand)?.trim().slice(0, 150);

  const category = first(params.category_id);

  const category_id =
    category && isUuid(category) ? category : undefined;

  return {
    q,
    mode,
    sort_by,
    page,
    min_price,
    max_price,
    brand: brand || undefined,
    category_id,
    min_rating: readNumber(first(params.min_rating), 0, 5),
    in_stock: first(params.in_stock) === "true",
  };
}

export function buildSearchHref(
  state: SearchUrlState
): string {
  const params = new URLSearchParams({
    q: state.q,
    mode: state.mode,
  });

  if (state.sort_by !== "relevance") {
    params.set("sort_by", state.sort_by);
  }

  if (state.page > 1) {
    params.set("page", String(state.page));
  }

  if (state.min_price !== undefined) {
    params.set("min_price", String(state.min_price));
  }

  if (state.max_price !== undefined) {
    params.set("max_price", String(state.max_price));
  }

  if (state.brand) {
    params.set("brand", state.brand);
  }

  if (state.category_id) {
    params.set("category_id", state.category_id);
  }

  if (state.min_rating !== undefined) {
    params.set("min_rating", String(state.min_rating));
  }

  if (state.in_stock) {
    params.set("in_stock", "true");
  }

  return `/search?${params.toString()}`;
}