import { notFound } from "next/navigation";
import { ProductDetailsContent } from "@/components/products/product-details-content";

type ProductPageProps = {
  params: Promise<{
    id: string;
  }>;
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default async function ProductPage({
  params,
}: ProductPageProps) {
  const { id } = await params;

  if (!UUID_PATTERN.test(id)) {
    notFound();
  }

  return <ProductDetailsContent key={id} productId={id} />;
}