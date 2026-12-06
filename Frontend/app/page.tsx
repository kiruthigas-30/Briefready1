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
      {/* Layer 1: Independent 39-frame cinematic scroll experience */}
      <Hero />

      {/* Layer 2: Continuous orange-purple botanical artwork for all non-cinematic sections */}
      <div className="relative isolate overflow-x-clip bg-brand-deep">
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 z-0">
          <div
            className="sticky top-0 h-screen w-full bg-brand-deep bg-cover bg-center bg-no-repeat"
            style={{ backgroundImage: "url('/blank-page-bg')" }}
          >
            {/* Balanced dark translucent purple scrim keeps headings and cards readable while preserving the artwork */}
            <div className="absolute inset-0 bg-[#160B2C]/50" />
            <div className="absolute inset-0 bg-gradient-to-b from-[#160B2C]/55 via-[#160B2C]/25 to-[#160B2C]/65" />
          </div>
        </div>

        <div className="relative z-10">
          <HowItWorks />
          <Features />
          <DemoWorkspace />
          <FinalCta />
          <Footer />
        </div>
      </div>
    </main>
  );
}
