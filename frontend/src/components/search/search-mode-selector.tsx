"use client";

import { Type, BrainCircuit, Layers } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { SearchMode } from "@/types";

const modes = [
  {
    value: "keyword",
    label: "Keyword",
    icon: Type,
    description: "Match exact words and phrases.",
  },
  {
    value: "semantic",
    label: "Semantic",
    icon: BrainCircuit,
    description: "Search by meaning and intent.",
  },
  {
    value: "hybrid",
    label: "Hybrid",
    icon: Layers,
    description: "Combine keyword and semantic search.",
  },
] as const;

type SearchModeSelectorProps = {
  mode: SearchMode;
  onChange: (mode: SearchMode) => void;
};

export function SearchModeSelector({
  mode,
  onChange,
}: SearchModeSelectorProps) {
  const activeMode = modes.find((item) => item.value === mode);

  return (
    <div className="space-y-2">
      <div
        role="group"
        aria-label="Search mode"
        className="flex flex-wrap items-center gap-2"
      >
        {modes.map(({ value, label, icon: Icon }) => (
          <Button
            key={value}
            type="button"
            variant={mode === value ? "default" : "outline"}
            aria-pressed={mode === value}
            onClick={() => onChange(value)}
            className="min-h-11"
          >
            <Icon
              aria-hidden="true"
              className="size-4"
            />
            {label}
          </Button>
        ))}
      </div>

      <p className="text-xs text-muted-foreground">
        {activeMode?.description}
      </p>
    </div>
  );
}