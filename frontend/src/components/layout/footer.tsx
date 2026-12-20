import Link from "next/link";
import { Code2, Sparkles } from "lucide-react";
import { Logo } from "./logo";

export function Footer() {
  return (
    <footer className="mt-auto border-t border-border bg-card text-card-foreground">
      <div className="page-container py-10 sm:py-14">
        <div className="grid gap-10 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-4 sm:col-span-2">
            <Logo />

            <p className="max-w-sm text-sm leading-relaxed text-muted-foreground">
              Discover the right products with intelligent search,
              personalized recommendations and AI-powered product
              understanding.
            </p>

            <div className="flex items-center gap-2 text-sm font-medium text-primary">
              <Sparkles className="size-4" />
              Search smarter. Discover better.
            </div>
          </div>

          <div className="space-y-4">
            <h3 className="font-semibold">Discover</h3>

            <div className="flex flex-col gap-3 text-sm text-muted-foreground">
              <Link href="/" className="hover:text-primary">
                Home
              </Link>

              <Link href="/search" className="hover:text-primary">
                Explore products
              </Link>

              <Link
                href="/search?q=headphones"
                className="hover:text-primary"
              >
                Headphones
              </Link>

              <Link
                href="/search?q=smartwatch"
                className="hover:text-primary"
              >
                Smartwatches
              </Link>
            </div>
          </div>

          <div className="space-y-4">
            <h3 className="font-semibold">Project</h3>

            <a
              href="https://github.com/akashkuteX/SmartSearch"
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 text-sm text-muted-foreground hover:text-primary"
            >
              <Code2 className="size-4" />
              Source code
            </a>

            <p className="text-sm leading-relaxed text-muted-foreground">
              Built with Next.js, FastAPI, OpenSearch and intelligent
              recommendation systems.
            </p>
          </div>
        </div>

        <div className="mt-10 flex flex-col gap-3 border-t border-border pt-6 text-xs text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
          <p>© {new Date().getFullYear()} SmartSearch.</p>
          <p>An AI-powered product discovery platform.</p>
        </div>
      </div>
    </footer>
  );
}