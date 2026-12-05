"use client";

import { useRef } from "react";
import { ArrowRight } from "lucide-react";
import { useGSAP } from "@gsap/react";
import { gsap } from "@/lib/animations/gsap";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { AmbientCanvas } from "@/components/ui/ambient-canvas";
import { DoorwayFallback } from "@/components/sections/hero-fallback";
import { HeroSequenceCanvas } from "@/components/sections/hero-sequence-canvas";
import { cn } from "@/lib/utils";

const HEADLINE = ["Every", "great", "project", "begins", "with", "clarity."];

/**
 * Cinematic hero. The section is 400vh tall with a sticky 100vh stage, so the
 * 39-frame background sequence scrubs smoothly with scroll while golden mist
 * rises and the copy fades away. Scrub is reversible when scrolling up.
 */
export function Hero() {
  const wrapRef = useRef<HTMLElement>(null);
  const sceneRef = useRef<HTMLDivElement>(null);
  const mistRef = useRef<HTMLDivElement>(null);
  const copyRef = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();

  useGSAP(
    () => {
      if (reduced) return;

      gsap.from(".hero-word", {
        yPercent: 110,
        opacity: 0,
        filter: "blur(12px)",
        duration: 1.1,
        ease: "power3.out",
        stagger: 0.08,
        delay: 0.3,
      });
      gsap.from(".hero-reveal", {
        opacity: 0,
        y: 24,
        duration: 0.9,
        ease: "power2.out",
        stagger: 0.12,
        delay: 1.1,
      });

      gsap
        .timeline({
          scrollTrigger: {
            trigger: wrapRef.current,
            start: "top top",
            end: "bottom bottom",
            scrub: 0.6,
          },
        })
        .to(mistRef.current, { opacity: 0.9, ease: "none" }, 0)
        .to(copyRef.current, { opacity: 0, y: -80, ease: "none" }, 0);
    },
    { scope: wrapRef, dependencies: [reduced] },
  );

  return (
    <section
      id="home"
      ref={wrapRef}
      aria-labelledby="hero-heading"
      className={cn("relative", reduced ? "h-screen" : "h-[400vh]")}
    >
      <div className="sticky top-0 h-screen w-full overflow-hidden bg-brand-deep">
        <div ref={sceneRef} className="absolute inset-0 origin-center">
          <DoorwayFallback />
          <HeroSequenceCanvas containerRef={wrapRef} reducedMotion={reduced} />
        </div>

        <div
          ref={mistRef}
          className="pointer-events-none absolute inset-0 animate-mist bg-[radial-gradient(ellipse_at_50%_70%,rgba(253,230,138,0.35),transparent_60%)] opacity-40"
        />
        <AmbientCanvas className="pointer-events-none absolute inset-0 h-full w-full opacity-70" />
        <div className="absolute inset-0 bg-gradient-to-b from-brand-deep/60 via-transparent to-brand-deep/85" />

        <div ref={copyRef} className="relative z-10 flex h-full max-w-4xl flex-col justify-end px-6 pb-24 md:px-16 lg:px-24">
          <p className="hero-reveal mb-5 text-xs font-semibold uppercase tracking-[0.22em] text-brand-violet">
            AI-powered requirement intelligence
          </p>

          <h1
            id="hero-heading"
            className="font-heading text-[clamp(2.75rem,7vw,5.5rem)] font-bold leading-[1.02] tracking-tight text-white"
          >
            {HEADLINE.map((word, index) => {
              const isFinal = index === HEADLINE.length - 1;
              return (
                <span key={`${word}-${index}`}>
                  <span className="inline-block overflow-hidden pb-1 align-top">
                    <span
                      className={cn(
                        "hero-word inline-block",
                        isFinal && "text-brand-lime drop-shadow-[0_0_18px_rgba(182,243,74,0.35)]",
                      )}
                    >
                      {word}
                    </span>
                  </span>
                  {!isFinal && " "}
                </span>
              );
            })}
          </h1>

          <p className="hero-reveal mt-6 max-w-2xl font-heading text-xl text-white/90 md:text-2xl">
            Turn vague ideas into structured, actionable project briefs.
          </p>
          <p className="hero-reveal mt-4 max-w-xl text-base leading-relaxed text-white/70 md:text-lg">
            Understand client expectations. Discover missing requirements. Eliminate ambiguity. Build with confidence.
          </p>

          <div className="hero-reveal mt-9 flex flex-wrap items-center gap-4">
            <a
              href="#demo"
              className="group inline-flex items-center gap-2 rounded-full bg-brand-lime px-6 py-3.5 text-sm font-semibold text-brand-deep shadow-[0_0_28px_-8px_rgba(182,243,74,0.6)] transition hover:-translate-y-0.5"
            >
              Explore BriefReady
              <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" aria-hidden="true" />
            </a>
            <a
              href="#how-it-works"
              className="inline-flex items-center rounded-full border border-white/25 px-6 py-3.5 text-sm font-semibold text-white transition hover:bg-white/10"
            >
              See How It Works
            </a>
          </div>

          <p className="hero-reveal mt-10 text-sm italic text-white/60">
            Clarity before code. Confidence before commitment.
          </p>
        </div>
      </div>
    </section>
  );
}
