"use client";

import {
  useQuery,
  keepPreviousData,
} from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { useUserId } from "@/providers/user-provider";
import type { SearchParams } from "@/types";

type SearchOptions = {
  insights?: boolean;
};

export function useSearch(
  params: SearchParams,
  options: SearchOptions = {}
) {
  const userId = useUserId();

  const query: SearchParams = {
    mode: "hybrid",
    page: 1,
    page_size: 20,
    currency: "INR",
    ...params,
    user_id: userId ?? undefined,
  };

  return useQuery({
    queryKey: ["search", query],

    queryFn: async ({ signal }) => {
      const { data, response } = await api.GET(
        "/v1/search",
        {
          params: { query },
          signal,
        }
      );

      if (!response.ok || !data) {
        throw new Error(
          "Unable to retrieve search results."
        );
      }

      return data;
    },

    enabled: Boolean(query.q?.trim()),

    // Never show insights from an unrelated previous query.
    placeholderData: options.insights
      ? undefined
      : keepPreviousData,

    staleTime: 60_000,

    // AI inference should only be retried explicitly.
    ...(options.insights
      ? {
          retry: false,
          refetchOnWindowFocus: false,
          refetchOnReconnect: false,
        }
      : {}),
  });
}