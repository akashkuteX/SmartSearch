"use client";

import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { useUserId } from "@/providers/user-provider";
import type { InteractionType } from "@/types";

interface InteractionInput {
  productId: string;
  eventType: InteractionType;
}

export function useInteraction() {
  const userId = useUserId();

  return useMutation({
    mutationFn: async ({
      productId,
      eventType,
    }: InteractionInput) => {
      if (!userId) {
        throw new Error("User identity is unavailable.");
      }

      const { data, response } = await api.POST(
        "/v1/interactions",
        {
          body: {
            user_id: userId,
            product_id: productId,
            event_type: eventType,
          },
          keepalive: true,
        }
      );

      if (!response.ok || !data) {
        throw new Error(
          "Unable to record interaction."
        );
      }

      return data;
    },

    retry: false,
  });
}