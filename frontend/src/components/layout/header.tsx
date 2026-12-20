"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, Sparkles, Compass, Search } from "lucide-react";
import { Logo } from "./logo";
import { ThemeSwitcher } from "./theme-switcher";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
  SheetClose,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

const navigation = [
  {
    label: "Discover",
    href: "/",
    icon: Compass,
  },
  {
    label: "Explore",
    href: "/search",
    icon: Search,
  },
];

export function Header() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-50 border-b border-border/80 bg-card/95 backdrop-blur-xl">
      <div className="page-container flex h-16 items-center justify-between gap-4 lg:h-20">
        <Logo />

        {/* Desktop navigation */}
        <nav
          aria-label="Main navigation"
          className="hidden items-center gap-2 md:flex"
        >
          {navigation.map(({ label, href, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={pathname === href ? "page" : undefined}
              className={cn(
                "flex items-center gap-2 rounded-lg px-4 py-2.5 text-sm font-medium transition-colors",
                pathname === href
                  ? "bg-primary/10 text-primary"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground"
              )}
            >
              <Icon className="size-4" />
              {label}
            </Link>
          ))}
        </nav>

        {/* Desktop actions */}
        <div className="hidden items-center gap-3 md:flex">
          <div className="hidden items-center gap-2 rounded-full bg-secondary px-4 py-2 text-xs font-semibold text-secondary-foreground lg:flex">
            <Sparkles className="size-4" />
            AI-powered discovery
          </div>

          <ThemeSwitcher />
        </div>

        {/* Mobile navigation */}
        <div className="md:hidden">
          <Sheet>
            <SheetTrigger
              render={
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-11"
                  aria-label="Open navigation"
                />
              }
            >
              <Menu className="size-6" />
            </SheetTrigger>

            <SheetContent
              side="right"
              className="w-[85%] max-w-sm overflow-y-auto"
            >
              <SheetHeader>
                <SheetTitle>SmartSearch</SheetTitle>
              </SheetHeader>

              <nav
                aria-label="Mobile navigation"
                className="flex flex-col gap-2 px-4 py-6"
              >
                {navigation.map(({ label, href, icon: Icon }) => (
                  <SheetClose
                    key={href}
                    nativeButton={false}
                    render={
                      <Link
                        href={href}
                        aria-current={
                          pathname === href ? "page" : undefined
                        }
                        className={cn(
                          "flex min-h-12 items-center gap-3 rounded-xl px-4 text-sm font-medium transition-colors",
                          pathname === href
                            ? "bg-primary/10 text-primary"
                            : "text-muted-foreground hover:bg-muted hover:text-foreground"
                        )}
                      />
                    }
                  >
                    <Icon className="size-5" />
                    {label}
                  </SheetClose>
                ))}
              </nav>

              {/* AI discovery indicator */}
              <div className="mx-4 flex items-center gap-2 rounded-xl bg-secondary p-4 text-sm text-secondary-foreground">
                <Sparkles className="size-5 shrink-0" />
                AI-powered product discovery
              </div>

              {/* Mobile theme switcher */}
              <div className="mx-4 mt-6 space-y-2 pb-4">
                <p className="text-sm font-medium text-muted-foreground">
                  Appearance
                </p>

                <ThemeSwitcher />
              </div>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  );
}