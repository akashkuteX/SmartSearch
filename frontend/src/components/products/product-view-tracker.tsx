"use client";

import { useEffect, useRef } from "react";
import { useInteraction } from "@/hooks/use-interaction";
import { useUserId } from "@/providers/user-provider";

type ProductViewTrackerProps = {
  productId: string;
};

export function ProductViewTracker({
  productId,
}: ProductViewTrackerProps) {
  const userId = useUserId();
  const { mutate: recordInteraction } = useInteraction();

  const recordedView = useRef<string | null>(null);

  useEffect(() => {
    if (!userId || !productId) return;

    const viewKey = `${userId}:${productId}`;

    function trackView() {
      // Do not track a page that has not become visible.
      if (document.visibilityState !== "visible") {
        return;
      }

      // Prevent duplicate events during this page visit.
      if (recordedView.current === viewKey) {
        return;
      }

      recordedView.current = viewKey;

      recordInteraction({
        productId,
        eventType: "impression",
      });
    }

    trackView();

    document.addEventListener(
      "visibilitychange",
      trackView
    );

    return () => {
      document.removeEventListener(
        "visibilitychange",
        trackView
      );
    };
  }, [userId, productId, recordInteraction]);

  return null;
}