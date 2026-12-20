import { SearchPageContent } from "@/components/search/search-page-content";
import { parseSearchParams } from "@/lib/search-params";

type SearchPageProps = {
  searchParams: Promise<
    Record<string, string | string[] | undefined>
  >;
};

export default async function SearchPage({
  searchParams,
}: SearchPageProps) {
  const params = await searchParams;
  const state = parseSearchParams(params);

  return <SearchPageContent state={state} />;
}