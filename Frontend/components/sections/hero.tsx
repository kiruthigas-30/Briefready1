"use client";

import { useRef, type MouseEvent } from "react";
import {
  ArrowRight,
  CheckCircle2,
  FileText,
  HelpCircle,
  Layers,
  ScanSearch,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import { useGSAP } from "@gsap/react";
import { gsap } from "@/lib/animations/gsap";
import { smoothScrollToId } from "@/lib/animations/smooth-scroll";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { AmbientCanvas } from "@/components/ui/ambient-canvas";
import { DoorwayFallback } from "@/components/sections/hero-fallback";
import { HeroSequenceCanvas } from "@/components/sections/hero-sequence-canvas";
import { cn } from "@/lib/utils";

const HERO_HEADLINE = ["Every", "great", "project", "begins", "with", "clarity."];
const INTRO_HEADLINE = ["From", "scattered", "conversations", "to", "structured", "clarity."];
const VALUE_HEADLINE = ["Stop", "guessing.", "Start", "building", "with", "confidence."];
const CTA_HEADLINE = ["Every", "successful", "project", "starts", "with", "the", "right", "questions."];

type BenefitItem = {
  text: string;
  icon: LucideIcon;
};

const CORE_BENEFITS: BenefitItem[] = [
  { text: "Understand client expectations.", icon: CheckCircle2 },
  { text: "Identify incomplete requirements.", icon: ScanSearch },
  { text: "Detect ambiguity and conflicts.", icon: Layers },
  { text: "Ask the right clarification questions.", icon: HelpCircle },
  { text: "Generate structured project briefs.", icon: FileText },
  { text: "Reduce misunderstandings before development.", icon: ShieldCheck },
];

function AnimatedWordHeadline({
  words,
  wordClassName,
  highlightIndices,
  className,
  id,
}: {
  words: string[];
  wordClassName: string;
  highlightIndices: number[];
  className?: string;
  id?: string;
}) {
  return (
    <h2 id={id} className={className}>
      {words.map((word, index) => {
        const isLast = index === words.length - 1;
        const isHighlight = highlightIndices.includes(index);
        return (
          <span key={`${word}-${index}`}>
            <span className="inline-block overflow-hidden pb-1 align-top">
              <span
                className={cn(
                  wordClassName,
                  "inline-block will-change-[transform,opacity,filter]",
                  isHighlight && "text-brand-lime drop-shadow-[0_0_18px_rgba(182,243,74,0.35)]",
                )}
              >
                {word}
              </span>
            </span>
            {!isLast && " "}
          </span>
        );
      })}
    </h2>
  );
}

/**
 * Extended cinematic landing experience. The 700vh section keeps the 39-frame
 * doorway-to-garden canvas pinned while a single coordinated GSAP ScrollTrigger
 * timeline synchronizes Hero Introduction, Product Introduction, Value Proposition
 * + 6 Core Benefits, and Final Landing CTA over one continuous garden world
 * before handing off seamlessly into How It Works.
 */
export function Hero() {
  const wrapRef = useRef<HTMLElement>(null);
  const sceneRef = useRef<HTMLDivElement>(null);
  const mistRef = useRef<HTMLDivElement>(null);
  const scrimRef = useRef<HTMLDivElement>(null);
  const handoffRef = useRef<HTMLDivElement>(null);

  const chapter1Ref = useRef<HTMLDivElement>(null);
  const chapter2Ref = useRef<HTMLDivElement>(null);
  const chapter3Ref = useRef<HTMLDivElement>(null);
  const chapter4Ref = useRef<HTMLDivElement>(null);

  const reduced = useReducedMotion();

  const handleSmoothNav =
    (targetId: string, duration?: number) => (event: MouseEvent<HTMLAnchorElement>) => {
      event.preventDefault();
      smoothScrollToId(targetId, duration ? { duration } : undefined);
    };

  useGSAP(
    () => {
      if (reduced) return;

      // Initial entrance for Hero Introduction when arriving at the top of the page.
      if (window.scrollY < 48) {
        gsap.from(".hero-word", {
          yPercent: 110,
          opacity: 0,
          filter: "blur(12px)",
          duration: 1.05,
          ease: "power3.out",
          stagger: 0.08,
          delay: 0.25,
        });
        gsap.from(".hero-reveal", {
          opacity: 0,
          y: 24,
          duration: 0.85,
          ease: "power2.out",
          stagger: 0.11,
          delay: 0.95,
        });
      }

      // Ensure Chapters 2-4 begin hidden until scrubbed onto the timeline.
      gsap.set([chapter2Ref.current, chapter3Ref.current, chapter4Ref.current], {
        autoAlpha: 0,
      });

      const tl = gsap.timeline({
        defaults: { ease: "none" },
        scrollTrigger: {
          trigger: wrapRef.current,
          start: "top top",
          end: "bottom bottom",
          scrub: 0.65,
        },
      });

      // Lock total timeline duration to 100 units for exact 0%-100% progress mapping.
      tl.to({}, { duration: 100 }, 0);

      // Atmospheric layers synchronized across the doorway-to-sunset-garden arc.
      tl.fromTo(mistRef.current, { opacity: 0.4 }, { opacity: 0.85, duration: 50 }, 0)
        .to(mistRef.current, { opacity: 0.35, duration: 50 }, 50)
        .fromTo(scrimRef.current, { opacity: 0.25 }, { opacity: 0.58, duration: 22 }, 0)
        .to(scrimRef.current, { opacity: 0.72, duration: 54 }, 22)
        .to(scrimRef.current, { opacity: 0.48, duration: 24 }, 76)
        .fromTo(handoffRef.current, { opacity: 0 }, { opacity: 1, duration: 7, ease: "power1.inOut" }, 93);

      // Chapter 1 (0% - 24%): Hero Introduction stays readable at start, then fades into doorway.
      tl.fromTo(
        chapter1Ref.current,
        { autoAlpha: 1, y: 0, filter: "blur(0px)" },
        { autoAlpha: 1, y: -12, filter: "blur(0px)", duration: 15 },
        0,
      ).to(
        chapter1Ref.current,
        { autoAlpha: 0, y: -68, filter: "blur(10px)", duration: 9, ease: "power2.in" },
        15,
      );

      // Chapter 2 (25% - 49%): Product Introduction over the garden reveal.
      tl.fromTo(
        chapter2Ref.current,
        { autoAlpha: 0, y: 0, filter: "blur(0px)" },
        { autoAlpha: 1, y: 0, filter: "blur(0px)", duration: 2 },
        25,
      )
        .fromTo(
          ".intro-word",
          { opacity: 0, y: 26, filter: "blur(10px)" },
          { opacity: 1, y: 0, filter: "blur(0px)", duration: 4.5, stagger: 0.55, ease: "power2.out" },
          26,
        )
        .fromTo(
          ".intro-reveal",
          { opacity: 0, y: 20 },
          { opacity: 1, y: 0, duration: 4, stagger: 1.4, ease: "power2.out" },
          31,
        )
        .to(
          chapter2Ref.current,
          { autoAlpha: 0, y: -56, filter: "blur(8px)", duration: 6, ease: "power2.in" },
          43,
        );

      // Chapter 3 (50% - 80%): Value Proposition + 6 staggered Core Benefits.
      tl.fromTo(
        chapter3Ref.current,
        { autoAlpha: 0, y: 0, filter: "blur(0px)" },
        { autoAlpha: 1, y: 0, filter: "blur(0px)", duration: 2 },
        50,
      )
        .fromTo(
          ".value-word",
          { opacity: 0, y: 24, filter: "blur(10px)" },
          { opacity: 1, y: 0, filter: "blur(0px)", duration: 4.5, stagger: 0.45, ease: "power2.out" },
          51,
        )
        .fromTo(
          ".value-reveal",
          { opacity: 0, y: 18 },
          { opacity: 1, y: 0, duration: 3.8, stagger: 1.1, ease: "power2.out" },
          55,
        )
        .fromTo(
          ".benefit-card",
          { opacity: 0, y: 24, scale: 0.96 },
          { opacity: 1, y: 0, scale: 1, duration: 4.2, stagger: 0.9, ease: "power2.out" },
          58,
        )
        .to(
          chapter3Ref.current,
          { autoAlpha: 0, y: -52, filter: "blur(8px)", duration: 6, ease: "power2.in" },
          74,
        );

      // Chapter 4 (81% - 100%): Final Landing CTA over the full sunset garden.
      tl.fromTo(
        chapter4Ref.current,
        { autoAlpha: 0, y: 0, filter: "blur(0px)" },
        { autoAlpha: 1, y: 0, filter: "blur(0px)", duration: 2 },
        81,
      )
        .fromTo(
          ".cta-word",
          { opacity: 0, y: 24, filter: "blur(10px)" },
          { opacity: 1, y: 0, filter: "blur(0px)", duration: 4.5, stagger: 0.42, ease: "power2.out" },
          82,
        )
        .fromTo(
          ".cta-reveal",
          { opacity: 0, y: 20 },
          { opacity: 1, y: 0, duration: 4, stagger: 1.4, ease: "power2.out" },
          87,
        )
        .to(
          chapter4Ref.current,
          { y: -24, duration: 5, ease: "power1.inOut" },
          95,
        );
    },
    { scope: wrapRef, dependencies: [reduced] },
  );

  if (reduced) {
    return (
      <section
        id="home"
        ref={wrapRef}
        aria-labelledby="hero-heading"
        className="relative overflow-hidden bg-brand-deep text-white"
      >
        <div ref={sceneRef} className="pointer-events-none fixed inset-0 z-0 opacity-45">
          <DoorwayFallback />
          <HeroSequenceCanvas containerRef={wrapRef} reducedMotion={true} />
        </div>
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-brand-deep/70 via-brand-deep/65 to-brand-deep/90" />

        <div className="relative z-10 mx-auto max-w-6xl space-y-20 px-6 pb-24 pt-32 md:px-16 lg:px-24">
          <div className="max-w-4xl">
            <p className="mb-5 text-xs font-semibold uppercase tracking-[0.22em] text-brand-violet">
              AI-powered requirement intelligence
            </p>
            <h1
              id="hero-heading"
              className="font-heading text-[clamp(2.75rem,7vw,5.5rem)] font-bold leading-[1.02] tracking-tight text-white"
            >
              Every great project begins with{" "}
              <span className="text-brand-lime drop-shadow-[0_0_18px_rgba(182,243,74,0.35)]">clarity.</span>
            </h1>
            <p className="mt-6 max-w-2xl font-heading text-xl text-white/90 md:text-2xl">
              Turn vague ideas into structured, actionable project briefs.
            </p>
            <p className="mt-4 max-w-xl text-base leading-relaxed text-white/70 md:text-lg">
              Understand client expectations. Discover missing requirements. Eliminate ambiguity. Build with confidence.
            </p>
            <div className="mt-9 flex flex-wrap items-center gap-4">
              <a
                href="#demo"
                onClick={handleSmoothNav("demo")}
                className="group inline-flex items-center gap-2 rounded-full bg-brand-lime px-6 py-3.5 text-sm font-semibold text-brand-deep shadow-[0_0_28px_-8px_rgba(182,243,74,0.6)] transition"
              >
                Explore BriefReady
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </a>
              <a
                href="#how-it-works"
                onClick={handleSmoothNav("how-it-works")}
                className="inline-flex items-center rounded-full border border-white/25 px-6 py-3.5 text-sm font-semibold text-white"
              >
                See How It Works
              </a>
            </div>
            <p className="mt-10 text-sm italic text-white/60">
              Clarity before code. Confidence before commitment.
            </p>
          </div>

          <div className="max-w-3xl">
            <p className="mb-4 text-xs font-semibold uppercase tracking-[0.22em] text-brand-violet">
              Product introduction
            </p>
            <h2 className="font-heading text-[clamp(2rem,4.8vw,3.75rem)] font-bold leading-[1.06] tracking-tight text-white">
              From scattered conversations to{" "}
              <span className="text-brand-lime">structured clarity.</span>
            </h2>
            <p className="mt-5 max-w-2xl text-base leading-relaxed text-white/80 md:text-lg">
              BriefReady transforms unstructured client communication into clear, validated and actionable project
              requirements through an intelligent AI-powered workflow.
            </p>
          </div>

          <div>
            <p className="mb-4 text-xs font-semibold uppercase tracking-[0.22em] text-brand-violet">
              Why BriefReady
            </p>
            <h2 className="max-w-3xl font-heading text-[clamp(2rem,4.5vw,3.5rem)] font-bold leading-[1.06] tracking-tight text-white">
              Stop guessing. Start building with <span className="text-brand-lime">confidence.</span>
            </h2>
            <p className="mt-4 max-w-2xl text-base leading-relaxed text-white/80 md:text-lg">
              Understand what clients actually need before development begins. BriefReady helps teams identify missing
              details, resolve ambiguity and establish a shared understanding of project scope.
            </p>
            <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {CORE_BENEFITS.map((benefit, index) => {
                const Icon = benefit.icon;
                return (
                  <div
                    key={benefit.text}
                    className="flex items-start gap-3 rounded-2xl border border-white/15 bg-brand-deep/70 p-4 backdrop-blur-md"
                  >
                    <Icon className="mt-0.5 h-5 w-5 shrink-0 text-brand-lime" aria-hidden="true" />
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-violet">
                        0{index + 1}
                      </p>
                      <p className="mt-1 text-sm font-medium text-white/95">{benefit.text}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="max-w-3xl">
            <h2 className="font-heading text-[clamp(2rem,4.8vw,3.75rem)] font-bold leading-[1.06] tracking-tight text-white">
              Every successful project starts with the <span className="text-brand-lime">right questions.</span>
            </h2>
            <p className="mt-4 text-lg text-white/85">Bring clarity to your next project with BriefReady.</p>
            <div className="mt-8">
              <a
                href="#how-it-works"
                onClick={handleSmoothNav("how-it-works")}
                className="group inline-flex items-center gap-2 rounded-full bg-brand-lime px-6 py-3.5 text-sm font-semibold text-brand-deep"
              >
                Explore How It Works
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </a>
            </div>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section id="home" ref={wrapRef} aria-labelledby="hero-heading" className="relative h-[700vh]">
      <div className="sticky top-0 h-screen w-full overflow-hidden bg-brand-deep">
        {/* Background: DoorwayFallback + 39-frame scroll-linked canvas */}
        <div ref={sceneRef} className="absolute inset-0 origin-center">
          <DoorwayFallback />
          <HeroSequenceCanvas containerRef={wrapRef} reducedMotion={reduced} />
        </div>

        {/* Atmospheric mist, ambient motes, and subtle readability scrim */}
        <div
          ref={mistRef}
          className="pointer-events-none absolute inset-0 animate-mist bg-[radial-gradient(ellipse_at_50%_70%,rgba(253,230,138,0.35),transparent_60%)] opacity-40"
        />
        <AmbientCanvas className="pointer-events-none absolute inset-0 h-full w-full opacity-70" />
        <div
          ref={scrimRef}
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_center,rgba(22,11,44,0.45)_0%,rgba(22,11,44,0.68)_100%)] opacity-25"
        />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-brand-deep/60 via-transparent to-brand-deep/85" />

        {/* Chapter 1: Existing Hero Introduction (0% - 25%) */}
        <div
          ref={chapter1Ref}
          className="pointer-events-none absolute inset-0 z-10 flex h-full max-w-4xl flex-col justify-end px-6 pb-24 md:px-16 lg:px-24"
        >
          <p className="hero-reveal mb-5 text-xs font-semibold uppercase tracking-[0.22em] text-brand-violet">
            AI-powered requirement intelligence
          </p>

          <h1
            id="hero-heading"
            className="font-heading text-[clamp(2.75rem,7vw,5.5rem)] font-bold leading-[1.02] tracking-tight text-white"
          >
            {HERO_HEADLINE.map((word, index) => {
              const isFinal = index === HERO_HEADLINE.length - 1;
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
              onClick={handleSmoothNav("demo", 5.0)}
              className="pointer-events-auto group inline-flex items-center gap-2 rounded-full bg-brand-lime px-6 py-3.5 text-sm font-semibold text-brand-deep shadow-[0_0_28px_-8px_rgba(182,243,74,0.6)] transition hover:-translate-y-0.5"
            >
              Explore BriefReady
              <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" aria-hidden="true" />
            </a>
            <a
              href="#how-it-works"
              onClick={handleSmoothNav("how-it-works", 4.2)}
              className="pointer-events-auto inline-flex items-center rounded-full border border-white/25 px-6 py-3.5 text-sm font-semibold text-white transition hover:bg-white/10"
            >
              See How It Works
            </a>
          </div>

          <p className="hero-reveal mt-10 text-sm italic text-white/60">
            Clarity before code. Confidence before commitment.
          </p>
        </div>

        {/* Chapter 2: Product Introduction (23% - 51%) */}
        <div
          ref={chapter2Ref}
          className="pointer-events-none absolute inset-0 z-10 flex items-center px-6 pt-16 md:px-16 lg:px-24"
        >
          <div className="mx-auto w-full max-w-5xl">
            <p className="intro-reveal mb-4 text-xs font-semibold uppercase tracking-[0.22em] text-brand-violet">
              Product introduction
            </p>
            <AnimatedWordHeadline
              words={INTRO_HEADLINE}
              wordClassName="intro-word"
              highlightIndices={[4, 5]}
              className="max-w-4xl font-heading text-[clamp(2.25rem,5.5vw,4.25rem)] font-bold leading-[1.06] tracking-tight text-white drop-shadow-[0_6px_28px_rgba(22,11,44,0.55)]"
            />
            <p className="intro-reveal mt-6 max-w-2xl text-base leading-relaxed text-white/85 md:text-xl">
              BriefReady transforms unstructured client communication into clear, validated and actionable project
              requirements through an intelligent AI-powered workflow.
            </p>
          </div>
        </div>

        {/* Chapter 3: Value Proposition & 6 Core Benefits (49% - 81%) */}
        <div
          ref={chapter3Ref}
          className="pointer-events-none absolute inset-0 z-10 flex items-center px-6 pt-16 md:px-16 lg:px-24"
        >
          <div className="mx-auto w-full max-w-6xl">
            <p className="value-reveal mb-3 text-xs font-semibold uppercase tracking-[0.22em] text-brand-violet">
              Core capabilities
            </p>
            <AnimatedWordHeadline
              words={VALUE_HEADLINE}
              wordClassName="value-word"
              highlightIndices={[5]}
              className="max-w-4xl font-heading text-[clamp(1.75rem,4.5vw,3.5rem)] font-bold leading-[1.06] tracking-tight text-white drop-shadow-[0_6px_28px_rgba(22,11,44,0.55)]"
            />
            <p className="value-reveal mt-3 max-w-3xl text-sm leading-relaxed text-white/85 sm:mt-4 sm:text-base md:text-lg">
              Understand what clients actually need before development begins. BriefReady helps teams identify missing
              details, resolve ambiguity and establish a shared understanding of project scope.
            </p>

            <div className="mt-5 grid grid-cols-1 gap-2.5 sm:mt-8 sm:grid-cols-2 sm:gap-4 lg:grid-cols-3">
              {CORE_BENEFITS.map((benefit, index) => {
                const Icon = benefit.icon;
                return (
                  <div
                    key={benefit.text}
                    className="benefit-card flex items-center gap-3 rounded-2xl border border-white/15 bg-brand-deep/60 px-4 py-2.5 backdrop-blur-md sm:items-start sm:p-5"
                  >
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-brand-lime/15 text-brand-lime sm:h-9 sm:w-9">
                      <Icon className="h-4 w-4 sm:h-5 sm:w-5" aria-hidden="true" />
                    </div>
                    <div className="min-w-0">
                      <p className="hidden text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-violet sm:block">
                        Benefit 0{index + 1}
                      </p>
                      <p className="text-xs font-medium leading-snug text-white/95 sm:mt-1 sm:text-sm md:text-[15px]">
                        {benefit.text}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Chapter 4: Final Landing CTA (79% - 100%) */}
        <div
          ref={chapter4Ref}
          className="pointer-events-none absolute inset-0 z-10 flex items-center px-6 pt-12 md:px-16 lg:px-24"
        >
          <div className="mx-auto max-w-4xl text-center">
            <p className="cta-reveal mb-4 text-xs font-semibold uppercase tracking-[0.22em] text-brand-violet">
              Clarity begins here
            </p>
            <AnimatedWordHeadline
              words={CTA_HEADLINE}
              wordClassName="cta-word"
              highlightIndices={[6, 7]}
              className="font-heading text-[clamp(2.25rem,5.2vw,4rem)] font-bold leading-[1.06] tracking-tight text-white drop-shadow-[0_6px_30px_rgba(22,11,44,0.65)]"
            />
            <p className="cta-reveal mx-auto mt-6 max-w-2xl text-lg text-white/85 md:text-xl">
              Bring clarity to your next project with BriefReady.
            </p>
            <div className="cta-reveal mt-9 flex justify-center">
              <a
                href="#how-it-works"
                onClick={handleSmoothNav("how-it-works")}
                className="pointer-events-auto group inline-flex items-center gap-2 rounded-full bg-brand-lime px-7 py-3.5 text-sm font-semibold text-brand-deep shadow-[0_0_28px_-8px_rgba(182,243,74,0.6)] transition hover:-translate-y-0.5"
              >
                Explore How It Works
                <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" aria-hidden="true" />
              </a>
            </div>
          </div>
        </div>

        {/* Seamless visual handoff into How It Works at the end of the cinematic stage */}
        <div
          ref={handoffRef}
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 bottom-0 z-20 h-32 bg-gradient-to-t from-brand-deep/85 via-brand-deep/35 to-transparent opacity-0"
        />
      </div>
    </section>
  );
}
