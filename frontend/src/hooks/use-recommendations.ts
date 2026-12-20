"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { useUserId } from "@/providers/user-provider";

export function useTrending(limit = 10) {
  return useQuery({
    queryKey: ["recommendations", "trending", limit],
    queryFn: async ({ signal }) => {
      const { data, response } = await api.GET(
        "/v1/recommendations/trending",
        {
          params: {
            query: { limit, currency: "INR" },
          },
          signal,
        }
      );

      if (!response.ok || !data) {
        throw new Error("Unable to load trending products.");
      }

      return data;
    },
    staleTime: 5 * 60_000,
  });
}

export function usePersonalized(limit = 20) {
  const userId = useUserId();

  return useQuery({
    queryKey: ["recommendations", "personalized", userId, limit],
    queryFn: async ({ signal }) => {
      if (!userId) {
        throw new Error("User identity is unavailable.");
      }

      const { data, response } = await api.GET(
        "/v1/recommendations/personalized",
        {
          params: {
            query: {
              user_id: userId,
              limit,
              currency: "INR",
            },
          },
          signal,
        }
      );

      if (!response.ok || !data) {
        throw new Error("Unable to load personalized products.");
      }

      return data;
    },
    enabled: Boolean(userId),
    staleTime: 60_000,
  });
}

export function useSimilar(productId: string, limit = 10) {
  return useQuery({
    queryKey: ["recommendations", "similar", productId, limit],
    queryFn: async ({ signal }) => {
      const { data, response } = await api.GET(
        "/v1/recommendations/similar/{product_id}",
        {
          params: {
            path: { product_id: productId },
            query: { limit, currency: "INR" },
          },
          signal,
        }
      );

      if (!response.ok || !data) {
        throw new Error("Unable to load similar products.");
      }

      return data;
    },
    enabled: Boolean(productId),
    staleTime: 5 * 60_000,
  });
}