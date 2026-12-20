export function ProductDetailsSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading product details"
      aria-busy="true"
      className="animate-pulse space-y-8"
    >
      <div
        aria-hidden="true"
        className="grid gap-8 lg:grid-cols-2 lg:gap-12"
      >
        {/* Product image */}
        <div className="aspect-square rounded-2xl border border-border bg-card" />

        {/* Product summary */}
        <div className="space-y-6">
          <div className="h-4 w-24 rounded bg-muted" />

          <div className="space-y-3">
            <div className="h-9 w-full rounded bg-muted" />
            <div className="h-9 w-4/5 rounded bg-muted" />
            <div className="h-9 w-2/3 rounded bg-muted" />
          </div>

          <div className="h-5 w-32 rounded bg-muted" />

          <div className="space-y-3 border-y border-border py-6">
            <div className="h-10 w-36 rounded bg-muted" />
            <div className="h-4 w-48 rounded bg-muted" />
          </div>

          <div className="h-12 w-48 rounded-xl bg-muted" />
        </div>
      </div>

      {/* Description and specifications */}
      <div
        aria-hidden="true"
        className="grid gap-6 lg:grid-cols-3"
      >
        <div className="space-y-4 rounded-2xl border border-border bg-card p-6 lg:col-span-2">
          <div className="h-6 w-48 rounded bg-muted" />

          {Array.from({ length: 5 }, (_, index) => (
            <div
              key={index}
              className="h-4 w-full rounded bg-muted"
            />
          ))}
        </div>

        <div className="space-y-4 rounded-2xl border border-border bg-card p-6">
          <div className="h-6 w-40 rounded bg-muted" />
          <div className="h-4 w-full rounded bg-muted" />
          <div className="h-4 w-3/4 rounded bg-muted" />
          <div className="h-4 w-full rounded bg-muted" />
        </div>
      </div>
    </div>
  );
}