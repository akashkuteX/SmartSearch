import { SearchPageContent } from "@/components/search/search-page-content";

type SearchPageProps = {
  searchParams: Promise<{
    q?: string | string[];
  }>;
};

export default async function SearchPage({
  searchParams,
}: SearchPageProps) {
  const params = await searchParams;

  const query = (
    Array.isArray(params.q) ? params.q[0] : params.q ?? ""
  ).trim().slice(0, 300);

  return <SearchPageContent query={query} />;
}