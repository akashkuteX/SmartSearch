import { cn } from "@/lib/utils";

interface ProductGridSkeletonProps {
  count?: number;
  gridClassName?: string;
}

export function ProductGridSkeleton({
  count = 10,
  gridClassName,
}: ProductGridSkeletonProps) {
  return (
    <div
      role="status"
      aria-label="Loading products"
      aria-busy="true"
      className={cn(
        gridClassName ??
          "grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-5"
      )}
    >
      {Array.from({ length: count }, (_, index) => (
        <div
          key={index}
          aria-hidden="true"
          className="animate-pulse overflow-hidden rounded-2xl border border-border bg-card"
        >
          {/* Product image */}
          <div className="aspect-square w-full bg-muted" />

          {/* Product information */}
          <div className="space-y-3 p-4">
            {/* Brand */}
            <div className="h-3 w-16 rounded bg-muted" />

            {/* Product title */}
            <div className="space-y-2">
              <div className="h-4 w-full rounded bg-muted" />
              <div className="h-4 w-3/4 rounded bg-muted" />
            </div>

            {/* Rating */}
            <div className="h-4 w-12 rounded bg-muted" />

            {/* Price */}
            <div className="h-6 w-20 rounded bg-muted" />

            {/* Stock status */}
            <div className="h-3 w-16 rounded bg-muted" />
          </div>
        </div>
      ))}
    </div>
  );
}