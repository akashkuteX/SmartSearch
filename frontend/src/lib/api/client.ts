import createClient from "openapi-fetch";
import type { paths } from "@/types/api.generated";

// All requests pass through the Next.js backend proxy.
export const api = createClient<paths>({
  baseUrl: "/api",
});