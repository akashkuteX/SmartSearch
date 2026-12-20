import { SearchBar } from "@/components/search/search-bar";

export function HeroSection() {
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

        <SearchBar />

        <p className="text-sm text-muted-foreground">
          Try searching by product, budget, features or use case.
        </p>
      </div>
    </section>
  );
}