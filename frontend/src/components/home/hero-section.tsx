"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { Button } from "@/components/ui/button";

export function HeroSection() {
  const router = useRouter();
  const [query, setQuery] = useState("");

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedQuery = query.trim();

    if (!trimmedQuery) return;

    const params = new URLSearchParams({
      q: trimmedQuery,
    });

    router.push(`/search?${params.toString()}`);
  }

  return (
    <section className="page-container section-spacing">
      <div className="mx-auto flex max-w-3xl flex-col items-center gap-6 py-6 text-center sm:py-10 lg:py-16">
        <h1 className="text-balance text-3xl font-bold tracking-tight sm:text-5xl lg:text-6xl">
          Find what you&apos;re looking for.
        </h1>

        <p className="max-w-xl text-balance text-base leading-relaxed text-muted-foreground sm:text-lg">
          Describe what you need. Discover products that match
          your intent.
        </p>

        {/* Primary search form */}
        <form
          role="search"
          onSubmit={handleSearch}
          className="flex w-full items-center gap-2 rounded-xl border border-input bg-card p-2 shadow-sm transition-shadow focus-within:ring-2 focus-within:ring-ring/50"
        >
          <Search
            aria-hidden="true"
            className="ml-2 size-5 shrink-0 text-muted-foreground sm:ml-3"
          />

          <input
            type="search"
            name="q"
            aria-label="Search products"
            placeholder="Search for products..."
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            className="min-h-12 min-w-0 flex-1 bg-transparent px-1 text-base text-foreground outline-none placeholder:text-muted-foreground"
          />

          <Button
            type="submit"
            disabled={!query.trim()}
            className="h-12 shrink-0 rounded-lg px-4 sm:px-6"
          >
            Search
          </Button>
        </form>

        <p className="text-sm text-muted-foreground">
          Try searching by product, budget, features or use case.
        </p>
      </div>
    </section>
  );
}