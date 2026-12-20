"use client";

import { useState } from "react";
import { SlidersHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import type { SearchUrlState } from "@/lib/search-params";
import { SearchFilters } from "./search-filters";

type MobileFiltersProps = {
  state: SearchUrlState;
  onApply: (updates: Partial<SearchUrlState>) => void;
};

export function MobileFilters({
  state,
  onApply,
}: MobileFiltersProps) {
  const [open, setOpen] = useState(false);

  function handleApply(updates: Partial<SearchUrlState>) {
    onApply(updates);
    setOpen(false);
  }

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        render={
          <Button
            variant="outline"
            className="h-11 lg:hidden"
          />
        }
      >
        <SlidersHorizontal className="size-4" />
        Filters
      </SheetTrigger>

      <SheetContent
        side="left"
        className="w-[85%] max-w-sm overflow-y-auto"
      >
        <SheetHeader>
          <SheetTitle>Refine your search</SheetTitle>
        </SheetHeader>

        <div className="px-4 pb-6">
          <SearchFilters
            key={JSON.stringify(state)}
            state={state}
            onApply={handleApply}
          />
        </div>
      </SheetContent>
    </Sheet>
  );
}