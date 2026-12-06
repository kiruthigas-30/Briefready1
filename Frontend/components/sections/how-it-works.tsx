"use client";

import { useRef } from "react";
import { BrainCircuit, FileCheck, MessageSquareText, ScanSearch, type LucideIcon } from "lucide-react";
import { useGSAP } from "@gsap/react";
import { gsap, ScrollTrigger } from "@/lib/animations/gsap";
import { prefersReducedMotion } from "@/lib/motion";

type Step = {
  number: string;
  title: string;
  description: string;
  icon: LucideIcon;
  gradient: string;
};

const STEPS: Step[] = [
  {
    number: "01",
    title: "Capture the request",
    description: "Bring client messages, project descriptions and unstructured requirements into one workspace.",
    icon: MessageSquareText,
    gradient: "from-brand-violet to-brand-purple",
  },
  {
    number: "02",
    title: "Understand with AI",
    description: "Extract functional requirements, constraints, deliverables and project expectations.",
    icon: BrainCircuit,
    gradient: "from-brand-purple to-brand-deep",
  },
  {
    number: "03",
    title: "Discover what is missing",
    description: "Identify ambiguous statements, missing information and potential requirement conflicts with source evidence.",
    icon: ScanSearch,
    gradient: "from-brand-deep to-brand-dark",
  },
  {
    number: "04",
    title: "Build with confidence",
    description: "Generate structured project briefs, clarification questions and actionable deliverables.",
    icon: FileCheck,
    gradient: "from-brand-dark to-brand-purple",
  },
];

export function HowItWorks() {
  const ref = useRef<HTMLElement>(null);

  useGSAP(
    () => {
      if (prefersReducedMotion()) return;

      gsap.fromTo(
        ".timeline-line-x",
        { scaleX: 0 },
        {
          scaleX: 1,
          ease: "none",
          scrollTrigger: { trigger: ref.current, start: "top 55%", end: "bottom 60%", scrub: true },
        },
      );
      gsap.fromTo(
        ".timeline-line-y",
        { scaleY: 0 },
        {
          scaleY: 1,
          ease: "none",
          scrollTrigger: { trigger: ref.current, start: "top 55%", end: "bottom 60%", scrub: true },
        },
      );
      const cards = gsap.utils.toArray<HTMLElement>(".step-card", ref.current);
      if (cards.length > 0) {
        let played = false;
        const reveal = () => {
          if (played) return;
          played = true;
          gsap.to(cards, {
            opacity: 1,
            y: 0,
            duration: 0.9,
            ease: "power3.out",
            stagger: 0.14,
            overwrite: "auto",
          });
        };

        gsap.set(cards, { opacity: 0, y: 48 });

        ScrollTrigger.create({
          trigger: ".steps",
          start: "top 85%",
          end: "bottom 10%",
          onEnter: reveal,
          onEnterBack: reveal,
        });

        const stepsEl = ref.current?.querySelector(".steps");
        const rect = stepsEl?.getBoundingClientRect();
        if (rect && rect.top <= window.innerHeight * 0.85 && rect.bottom >= 0) {
          reveal();
        }
      }
    },
    { scope: ref },
  );

  return (
    <section id="how-it-works" ref={ref} className="relative px-6 py-28 md:px-12 lg:px-24">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-20 bg-gradient-to-b from-brand-deep/45 to-transparent"
      />
      <div className="relative mx-auto max-w-7xl">
        <div className="max-w-3xl">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-brand-lime">How it works</p>
          <h2 className="mt-4 font-heading text-[clamp(2.25rem,4.5vw,3.5rem)] font-bold leading-[1.08] tracking-tight text-white drop-shadow-[0_4px_24px_rgba(22,11,44,0.55)]">
            From scattered conversations to structured clarity.
          </h2>
          <p className="mt-6 max-w-2xl text-base leading-relaxed text-white/85 md:text-lg">
            BriefReady transforms unstructured client communication into clear, validated and actionable project
            requirements through an intelligent AI-powered workflow.
          </p>
        </div>

        <div className="steps relative mt-20">
          {/* Desktop horizontal connector */}
          <div className="absolute left-[12.5%] right-[12.5%] top-10 hidden h-px bg-white/20 md:block">
            <div className="timeline-line-x absolute inset-0 origin-left bg-gradient-to-r from-brand-violet via-brand-purple to-brand-lime" />
          </div>
          {/* Mobile vertical connector */}
          <div className="absolute bottom-0 left-7 top-0 w-px bg-white/20 md:hidden">
            <div className="timeline-line-y absolute inset-0 origin-top bg-gradient-to-b from-brand-violet via-brand-purple to-brand-lime" />
          </div>

          <ol className="relative grid gap-10 md:grid-cols-4 md:gap-6">
            {STEPS.map((step) => {
              const Icon = step.icon;
              return (
                <li
                  key={step.number}
                  className="step-card group flex gap-6 rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:flex-col md:items-center md:text-center"
                >
                  <div className="relative shrink-0">
                    <div
                      className={`flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br ${step.gradient} text-white shadow-[0_14px_30px_-12px_rgba(109,40,217,0.7)] transition duration-500 group-hover:-translate-y-1 group-hover:rotate-3`}
                    >
                      <Icon className="h-6 w-6" aria-hidden="true" />
                    </div>
                    <span className="absolute -right-2 -top-2 rounded-full bg-brand-lime px-1.5 py-0.5 text-[10px] font-bold text-brand-deep">
                      {step.number}
                    </span>
                  </div>
                  <div className="pt-1 md:pt-4">
                    <h3 className="font-heading text-[22px] font-semibold leading-snug">
                      {step.title}
                    </h3>
                    <p className="mt-3 text-sm leading-relaxed text-brand-deep/75 md:text-[15px]">{step.description}</p>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </section>
  );
}
