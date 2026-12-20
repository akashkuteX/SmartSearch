import { SearchPageContent } from "@/components/search/search-page-content";
import type { SearchMode } from "@/types";

type SearchPageProps = {
  searchParams: Promise<{
    q?: string | string[];
    mode?: string | string[];
  }>;
};

export default async function SearchPage({
  searchParams,
}: SearchPageProps) {
  const params = await searchParams;

  const query = (
    Array.isArray(params.q) ? params.q[0] : params.q ?? ""
  ).trim().slice(0, 300);

  const rawMode = Array.isArray(params.mode)
    ? params.mode[0]
    : params.mode;

  const mode: SearchMode =
    rawMode === "keyword" || rawMode === "semantic"
      ? rawMode
      : "hybrid";

  return (
    <SearchPageContent
      query={query}
      mode={mode}
    />
  );
}