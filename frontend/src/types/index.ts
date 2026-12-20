import type { components, paths } from "./api.generated";

export type Product = components["schemas"]["SearchHit"];

export type SearchResponse =
  components["schemas"]["EnrichedSearchResponse"];

export type Recommendation =
  components["schemas"]["RecommendationHit"];

export type RecommendationResponse =
  components["schemas"]["RecommendationResponse"];

export type InteractionRequest =
  components["schemas"]["InteractionRequest"];

export type InteractionType = InteractionRequest["event_type"];

export type SearchParams = NonNullable<
  paths["/v1/search"]["get"]["parameters"]["query"]
>;

export type SearchMode = NonNullable<SearchParams["mode"]>;
export type SearchSort = NonNullable<SearchParams["sort_by"]>;
export type ProductDetails =
  components["schemas"]["ProductDetails"];