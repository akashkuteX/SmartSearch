import Link from "next/link";
import { Search, Sparkles } from "lucide-react";

export function Logo() {
  return (
    <Link
      href="/"
      aria-label="SmartSearch home"
      className="inline-flex shrink-0 items-center gap-2.5"
    >
      <div className="relative flex size-10 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
        <Search className="size-5" strokeWidth={2.5} />

        <Sparkles className="absolute right-1 top-1 size-3" />
      </div>

      <span className="text-xl font-bold tracking-tight">
        Smart<span className="text-primary">Search</span>
      </span>
    </Link>
  );
}