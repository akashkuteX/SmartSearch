import Link from "next/link";
import {
  Headphones,
  Smartphone,
  Watch,
  Cable,
  BatteryCharging,
  Speaker,
} from "lucide-react";

const categories = [
  {
    name: "Headphones",
    query: "headphones",
    icon: Headphones,
  },
  {
    name: "Smartphones",
    query: "smartphones",
    icon: Smartphone,
  },
  {
    name: "Smartwatches",
    query: "smartwatches",
    icon: Watch,
  },
  {
    name: "USB cables",
    query: "USB cables",
    icon: Cable,
  },
  {
    name: "Power banks",
    query: "power banks",
    icon: BatteryCharging,
  },
  {
    name: "Speakers",
    query: "speakers",
    icon: Speaker,
  },
];

export function CategorySection() {
  return (
    <section
      aria-labelledby="category-heading"
      className="page-container pb-10 sm:pb-14"
    >
      <h2
        id="category-heading"
        className="mb-6 text-xl font-semibold tracking-tight sm:text-2xl"
      >
        Shop by category
      </h2>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-6">
        {categories.map(({ name, query, icon: Icon }) => (
          <Link
            key={query}
            href={{
              pathname: "/search",
              query: { q: query },
            }}
            className="group flex flex-col items-center justify-center gap-3 rounded-xl border border-border bg-card p-5 text-center transition-colors hover:border-primary/40 hover:bg-accent/30 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring sm:p-6"
          >
            <div className="flex size-14 items-center justify-center rounded-xl bg-secondary text-secondary-foreground transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
              <Icon
                aria-hidden="true"
                className="size-7"
              />
            </div>

            <span className="text-sm font-medium text-card-foreground">
              {name}
            </span>
          </Link>
        ))}
      </div>
    </section>
  );
}