"use client";

import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  ExternalLink,
  PackageSearch,
  RefreshCw,
  Star,
} from "lucide-react";

import type { ProductDetails } from "@/types";
import { useProduct, ProductRequestError } from "@/hooks/use-product";
import { useSimilar } from "@/hooks/use-recommendations";

import { formatPrice, formatRating, formatNumber } from "@/lib/format";

import { Button } from "@/components/ui/button";
import { ProductImage } from "./product-image";
import { ProductCollection } from "./product-collection";
import { ProductDetailsSkeleton } from "./product-details-skeleton";
import { ProductViewTracker } from "./product-view-tracker";

type ProductDetailsContentProps = {
  productId: string;
};

const INTERNAL_ATTRIBUTES = new Set([
  "source",
  "product_url",
  "rating_count",
  "category_path",
  "stock_is_synthetic",
]);

function getRetailerUrl(value: unknown): string | null {
  if (typeof value !== "string") return null;

  try {
    const url = new URL(value);

    const allowedHosts = ["amazon.in", "www.amazon.in"];

    if (
      url.protocol !== "https:" ||
      !allowedHosts.includes(url.hostname) ||
      url.username ||
      url.password ||
      url.port
    ) {
      return null;
    }

    return url.toString();
  } catch {
    return null;
  }
}

function formatAttribute(value: unknown): string | null {
  if (typeof value === "string") {
    return value.trim() || null;
  }

  if (typeof value === "number") {
    return String(value);
  }

  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }

  if (Array.isArray(value)) {
    const values = value.map(formatAttribute).filter(Boolean);

    return values.length ? values.join(", ") : null;
  }

  return null;
}

export function ProductDetailsContent({
  productId,
}: ProductDetailsContentProps) {
  const {
    data: product,
    isPending,
    isError,
    error,
    refetch,
  } = useProduct(productId);

  return (
    <div className="page-container space-y-8 py-8 sm:py-10">
      <Link
        href="/search"
        className="inline-flex items-center gap-2 text-sm font-medium text-muted-foreground transition-colors hover:text-primary"
      >
        <ArrowLeft className="size-4" />
        Explore products
      </Link>

      {isPending ? (
        <ProductDetailsSkeleton />
      ) : isError && !product ? (
        <ProductError
          notFound={
            error instanceof ProductRequestError && error.status === 404
          }
          onRetry={() => refetch()}
        />
      ) : product ? (
        <>
          <ProductViewTracker productId={productId} />

          <ProductOverview product={product} />

          <ProductInformation product={product} />

          <SimilarProducts productId={productId} />
        </>
      ) : null}
    </div>
  );
}

function ProductOverview({ product }: { product: ProductDetails }) {
  const attributes: Record<string, unknown> = product.attributes ?? {};

  const retailerUrl = getRetailerUrl(attributes.product_url);

  const ratingCount =
    typeof attributes.rating_count === "number" &&
    Number.isFinite(attributes.rating_count) &&
    attributes.rating_count > 0
      ? attributes.rating_count
      : null;

  const hasKnownBrand =
    Boolean(product.brand) && product.brand.toLowerCase() !== "unknown";

  return (
    <section className="grid gap-8 lg:grid-cols-2 lg:gap-12">
      {/* Product image */}
      <div className="overflow-hidden rounded-2xl border border-border bg-card">
        <ProductImage
          key={product.product_id}
          imageUrl={product.image_url}
          alt={product.title}
          sizes="(max-width: 1023px) 100vw, 45vw"
        />
      </div>

      {/* Product information */}
      <div className="min-w-0 space-y-6">
        <div className="space-y-3">
          {hasKnownBrand && (
            <p className="text-sm font-medium text-primary">{product.brand}</p>
          )}

          <h1 className="break-words text-2xl font-bold tracking-tight sm:text-3xl lg:text-4xl">
            {product.title}
          </h1>

          {product.rating != null && (
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <Star className="size-5 fill-amber-400 text-amber-400" />

              <span className="font-semibold">
                {formatRating(product.rating)}
              </span>

              {ratingCount != null && (
                <span className="text-muted-foreground">
                  ({formatNumber(ratingCount)} ratings)
                </span>
              )}

              {product.review_count > 0 && (
                <span className="text-muted-foreground">
                  {formatNumber(product.review_count)} reviews
                </span>
              )}
            </div>
          )}
        </div>

        <div className="space-y-2 border-y border-border py-6">
          <p className="text-3xl font-bold tracking-tight sm:text-4xl">
            {formatPrice(product.price, product.currency)}
          </p>

          {attributes.stock_is_synthetic === false ? (
            <p className="text-sm text-muted-foreground">
              Catalog availability:{" "}
              {product.stock > 0 ? "In stock" : "Out of stock"}
            </p>
          ) : (
            <p className="text-sm text-muted-foreground">
              Check retailer for current availability.
            </p>
          )}
        </div>

        {retailerUrl && (
          <a
            href={retailerUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-primary px-6 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 sm:w-auto"
          >
            View on Amazon
            <ExternalLink className="size-4" />
          </a>
        )}

        <p className="text-xs text-muted-foreground">
          Prices and availability may differ from the retailer&apos;s current
          listing.
        </p>
      </div>
    </section>
  );
}

function ProductInformation({ product }: { product: ProductDetails }) {
  const attributes: Record<string, unknown> = product.attributes ?? {};

  const description = product.description
    .split("|")
    .map((part) => part.trim())
    .filter(Boolean);

  const category =
    typeof attributes.category_path === "string"
      ? attributes.category_path
          .split("|")
          .map((part) => part.trim())
          .filter(Boolean)
          .join(" / ")
      : null;

  const specifications = Object.entries(attributes)
    .filter(([key]) => !INTERNAL_ATTRIBUTES.has(key))
    .flatMap(([key, value]) => {
      const formatted = formatAttribute(value);

      return formatted
        ? [
            {
              label: key.replace(/_/g, " "),
              value: formatted,
            },
          ]
        : [];
    });

  return (
    <section className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      {description.length > 0 && (
        <div className="rounded-2xl border border-border bg-card p-5 sm:p-8">
          <h2 className="mb-5 text-xl font-semibold">About this product</h2>

          {description.length === 1 ? (
            <p className="break-words text-sm leading-7 text-muted-foreground">
              {description[0]}
            </p>
          ) : (
            <ul className="list-disc space-y-3 pl-5 text-sm leading-7 text-muted-foreground">
              {description.map((part, index) => (
                <li key={index} className="break-words">
                  {part}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="min-w-0 rounded-2xl border border-border bg-card p-5 sm:p-8">
        <h2 className="mb-5 text-xl font-semibold">Product information</h2>

        <dl className="divide-y divide-border text-sm">
          <Specification label="SKU" value={product.sku} />

          {category && <Specification label="Category" value={category} />}

          {specifications.map(({ label, value }) => (
            <Specification key={label} label={label} value={value} />
          ))}
        </dl>
      </div>
    </section>
  );
}

function Specification({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 py-3">
      <dt className="capitalize text-muted-foreground">{label}</dt>

      <dd className="break-words font-medium">{value}</dd>
    </div>
  );
}

function SimilarProducts({ productId }: { productId: string }) {
  const { data, isPending, isError, refetch } = useSimilar(productId, 5);

  const products = data?.results.filter(
    (product) => product.product_id !== productId,
  );

  return (
    <section className="space-y-6">
      <h2 className="text-2xl font-semibold tracking-tight">
        Similar products
      </h2>

      <ProductCollection
        products={products}
        isPending={isPending}
        isError={isError}
        onRetry={() => refetch()}
        loadingCount={5}
        emptyMessage="No similar products are available yet."
        errorMessage="We couldn't load similar products."
      />
    </section>
  );
}

function ProductError({
  notFound,
  onRetry,
}: {
  notFound: boolean;
  onRetry: () => void;
}) {
  const Icon = notFound ? PackageSearch : AlertCircle;

  return (
    <div
      role="alert"
      className="flex min-h-80 flex-col items-center justify-center gap-4 rounded-2xl border border-border bg-card p-8 text-center"
    >
      <Icon className="size-12 text-muted-foreground" />

      <h1 className="text-2xl font-semibold">
        {notFound ? "Product not found" : "Unable to load product"}
      </h1>

      <p className="text-sm text-muted-foreground">
        {notFound
          ? "This product may no longer be available."
          : "Something went wrong while loading product details."}
      </p>

      <div className="flex flex-wrap justify-center gap-3">
        {!notFound && (
          <Button variant="outline" onClick={onRetry}>
            <RefreshCw className="size-4" />
            Try again
          </Button>
        )}

        <Link
          href="/search"
          className="inline-flex min-h-10 items-center justify-center rounded-lg bg-primary px-4 text-sm font-medium text-primary-foreground"
        >
          Explore products
        </Link>
      </div>
    </div>
  );
}
