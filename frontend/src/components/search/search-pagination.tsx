"use client";

import {
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";

type SearchPaginationProps = {
  page: number;
  totalPages: number;
  onChange: (page: number) => void;
};

export function SearchPagination({
  page,
  totalPages,
  onChange,
}: SearchPaginationProps) {
  if (totalPages <= 1 && page <= 1) return null;

  const lastPage = Math.max(1, totalPages);

  return (
    <nav
      aria-label="Search result pages"
      className="flex flex-wrap items-center justify-center gap-3 pt-6"
    >
      <Button
        variant="outline"
        disabled={page <= 1}
        onClick={() =>
          onChange(Math.max(1, Math.min(page - 1, lastPage)))
        }
        className="h-11"
      >
        <ChevronLeft className="size-4" />
        Previous
      </Button>

      <span className="text-sm text-muted-foreground">
        Page {page} of {lastPage}
      </span>

      <Button
        variant="outline"
        disabled={page >= totalPages}
        onClick={() => onChange(page + 1)}
        className="h-11"
      >
        Next
        <ChevronRight className="size-4" />
      </Button>
    </nav>
  );
}