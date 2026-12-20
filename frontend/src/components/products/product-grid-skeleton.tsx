type ProductGridSkeletonProps = {
  count?: number;
};

export function ProductGridSkeleton({
  count = 5,
}: ProductGridSkeletonProps) {
  return (
    <div role="status" aria-label="Loading products">
      <div
        aria-hidden="true"
        className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-5"
      >
        {Array.from({ length: count }, (_, index) => (
          <div
            key={index}
            className="overflow-hidden rounded-xl border border-border bg-card motion-safe:animate-pulse"
          >
            <div className="aspect-square bg-muted" />

            <div className="space-y-3 p-4">
              {/* Brand */}
              <div className="h-3 w-1/3 rounded bg-muted" />

              {/* Product title */}
              <div className="space-y-2">
                <div className="h-4 w-full rounded bg-muted" />
                <div className="h-4 w-3/4 rounded bg-muted" />
              </div>

              {/* Rating */}
              <div className="h-3 w-1/4 rounded bg-muted" />

              {/* Price */}
              <div className="h-6 w-2/5 rounded bg-muted" />

              {/* Availability */}
              <div className="h-3 w-1/3 rounded bg-muted" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}