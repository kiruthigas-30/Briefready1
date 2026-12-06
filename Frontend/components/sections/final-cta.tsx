"use client";

import { ArrowRight } from "lucide-react";
import { AmbientCanvas } from "@/components/ui/ambient-canvas";
import { useAuthModal } from "@/components/auth/auth-modal-provider";

export function FinalCta() {
  const { openAuth } = useAuthModal();

  return (
    <section className="relative isolate overflow-hidden bg-gradient-to-b from-transparent via-brand-deep/15 to-brand-deep/25 px-6 py-32 text-white md:px-12">
      <div className="absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_50%_100%,rgba(253,230,138,0.22),transparent_60%),radial-gradient(ellipse_at_20%_0%,rgba(109,40,217,0.4),transparent_55%)]" />
      <AmbientCanvas density={0.00002} colours={["#A78BFA", "#B6F34A"]} className="absolute inset-0 -z-10 h-full w-full opacity-50" />

      <div className="relative mx-auto max-w-3xl text-center">
        <h2 className="font-heading text-[clamp(2.25rem,5vw,3.75rem)] font-bold leading-[1.08] tracking-tight">
          Your next project deserves a{" "}
          <span className="text-brand-lime">clearer beginning.</span>
        </h2>
        <p className="mx-auto mt-6 max-w-xl text-lg text-white/70">
          Stop guessing what clients mean. Start building with confidence.
        </p>

        <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
          <button
            type="button"
            onClick={() => openAuth("register")}
            className="group inline-flex items-center gap-2 rounded-full bg-brand-lime px-7 py-3.5 text-sm font-semibold text-brand-deep shadow-[0_0_30px_-8px_rgba(182,243,74,0.6)] transition hover:-translate-y-0.5"
          >
            Get Started
            <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" aria-hidden="true" />
          </button>
          <a
            href="#demo"
            className="inline-flex items-center rounded-full border border-white/25 px-7 py-3.5 text-sm font-semibold text-white transition hover:bg-white/10"
          >
            Explore the Demo
          </a>
        </div>
      </div>
    </section>
  );
}
