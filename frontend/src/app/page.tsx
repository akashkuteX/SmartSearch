import { HeroSection } from "@/components/home/hero-section";
import { CategorySection } from "@/components/home/category-section";
import { TrendingSection } from "@/components/home/trending-section";
import { PersonalizedSection } from "@/components/home/personalized-section";

export default function HomePage() {
  return (
    <div>
      <HeroSection />
      <CategorySection />
      <TrendingSection />
      <PersonalizedSection />
    </div>
  );
}