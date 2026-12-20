"use client";

import { useState } from "react";
import Image from "next/image";
import { ImageOff } from "lucide-react";

type ProductImageProps = {
  imageUrl?: string | null;
  alt?: string;
  sizes?: string;
};

function normalizeImageUrl(
  value?: string | null
): string | null {
  if (!value) return null;

  try {
    const url = new URL(value);

    if (
      url.protocol !== "https:" ||
      url.hostname !== "m.media-amazon.com" ||
      url.port !== ""
    ) {
      return null;
    }

    url.pathname = url.pathname.replace(
      /^\/images\/W\/WEBP_[^/]+\/images\/I\//,
      "/images/I/"
    );

    return url.toString();
  } catch {
    return null;
  }
}

export function ProductImage({
  imageUrl,
  alt = "",
  sizes = "(max-width: 639px) 50vw, (max-width: 1023px) 33vw, (max-width: 1279px) 25vw, 20vw",
}: ProductImageProps) {
  const [failed, setFailed] = useState(false);
  const normalizedUrl = normalizeImageUrl(imageUrl);

  if (!normalizedUrl || failed) {
    return (
      <div className="flex aspect-square flex-col items-center justify-center gap-2 bg-muted text-muted-foreground">
        <ImageOff
          aria-hidden="true"
          className="size-8"
        />

        <span className="text-xs">
          No image available
        </span>
      </div>
    );
  }

  return (
    <div className="relative aspect-square overflow-hidden bg-white">
      <Image
        src={normalizedUrl}
        alt={alt}
        fill
        sizes={sizes}
        className="object-contain p-4 transition-transform duration-300 group-hover:scale-105"
        onError={() => setFailed(true)}
      />
    </div>
  );
}