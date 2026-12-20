export function formatPrice(
  price: string | number,
  currency = "INR"
): string {
  const amount = Number(price);

  if (!Number.isFinite(amount)) return "Unavailable";

  return new Intl.NumberFormat(
    currency === "INR" ? "en-IN" : "en-US",
    {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
      minimumFractionDigits: 0,
    }
  ).format(amount);
}

export function formatRating(
  rating: string | number | null | undefined
): string {
  if (rating == null) return "Not rated";

  const value = Number(rating);

  return Number.isFinite(value)
    ? value.toFixed(1)
    : "Not rated";
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-IN").format(value);
}

export function formatLatency(milliseconds: number): string {
  return milliseconds >= 1000
    ? `${(milliseconds / 1000).toFixed(2)}s`
    : `${Math.round(milliseconds)}ms`;
}