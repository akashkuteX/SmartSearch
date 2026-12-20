"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";

export class ProductRequestError extends Error {
  constructor(public readonly status: number) {
    super(
      status === 404
        ? "Product not found."
        : "Unable to load product details."
    );

    this.name = "ProductRequestError";
  }
}

export function useProduct(productId: string) {
  return useQuery({
    queryKey: ["products", productId],

    queryFn: async ({ signal }) => {
      const { data, response } = await api.GET(
        "/v1/products/{product_id}",
        {
          params: {
            path: {
              product_id: productId,
            },
          },
          signal,
        }
      );

      if (!response.ok || !data) {
        throw new ProductRequestError(response.status);
      }

      return data;
    },

    enabled: Boolean(productId),

    staleTime: 5 * 60_000,

    retry: (failureCount, error) => {
      if (
        error instanceof ProductRequestError &&
        [404, 422].includes(error.status)
      ) {
        return false;
      }

      return failureCount < 1;
    },
  });
}