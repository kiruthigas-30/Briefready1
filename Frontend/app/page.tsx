import { Hero } from "@/components/sections/hero";
import { HowItWorks } from "@/components/sections/how-it-works";
import { Features } from "@/components/sections/features";
import { DemoWorkspace } from "@/components/demo/demo-workspace";
import { FinalCta } from "@/components/sections/final-cta";
import { Footer } from "@/components/layout/footer";

// One continuous, long-scrolling public page. No additional routes.
export default function HomePage() {
  return (
    <main>
      <Hero />
      <HowItWorks />
      <Features />
      <DemoWorkspace />
      <FinalCta />
      <Footer />
    </main>
  );
}
