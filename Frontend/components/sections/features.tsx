"use client";

import { useRef, type ReactNode } from "react";
import { useGSAP } from "@gsap/react";
import { gsap, ScrollTrigger } from "@/lib/animations/gsap";
import { prefersReducedMotion } from "@/lib/motion";
import { cn } from "@/lib/utils";

/* ---------- Feature visuals: small, purposeful, mostly CSS ---------- */

function ExtractionVisual() {
  return (
    <div className="relative h-32">
      <span className="animate-float-slow absolute left-0 top-1 rounded-md bg-brand-violet/15 px-2 py-1 text-[11px] text-brand-purple">
        &ldquo;browse products&rdquo;
      </span>
      <span className="animate-float-slow absolute left-8 top-14 rounded-md bg-brand-violet/15 px-2 py-1 text-[11px] text-brand-purple [animation-delay:1s]">
        &ldquo;ASAP&rdquo;
      </span>
      <div className="absolute right-0 top-2 w-44 rounded-xl border border-brand-deep/10 bg-white p-3 shadow-sm">
        <div className="h-2 w-20 rounded bg-brand-purple/70" />
        <div className="mt-2.5 h-2 w-32 rounded bg-brand-violet/40" />
        <div className="mt-2 h-2 w-24 rounded bg-brand-violet/40" />
        <div className="mt-2 h-2 w-28 rounded bg-brand-lime/70" />
      </div>
    </div>
  );
}

function ClassificationVisual() {
  const pills = [
    { label: "Confirmed", count: 4, cls: "bg-status-confirmed/10 text-status-confirmed" },
    { label: "Unclear", count: 2, cls: "bg-status-unclear/15 text-[#A16207]" },
    { label: "Missing", count: 2, cls: "bg-status-missing/10 text-status-missing" },
  ];
  return (
    <div className="flex h-32 flex-col justify-center gap-2.5">
      {pills.map((pill, index) => (
        <div
          key={pill.label}
          className={cn("flex items-center justify-between rounded-xl px-4 py-2.5 text-sm font-medium", pill.cls)}
          style={{ marginLeft: `${index * 14}px` }}
        >
          <span>{pill.label}</span>
          <span className="font-heading text-base font-bold">{pill.count}</span>
        </div>
      ))}
    </div>
  );
}

function EvidenceVisual() {
  return (
    <div className="flex h-32 flex-col justify-center gap-3">
      <p className="rounded-xl border border-brand-deep/10 bg-white p-3 text-xs leading-relaxed text-brand-deep/80">
        Customers should be able to{" "}
        <mark className="rounded bg-brand-lime/60 px-0.5 text-brand-deep">register</mark> and{" "}
        <mark className="rounded bg-brand-lime/60 px-0.5 text-brand-deep">make payments</mark>.
      </p>
      <div className="flex items-center gap-2 pl-4 text-[11px] text-brand-purple">
        <span className="h-2 w-2 rounded-full bg-brand-purple" />
        <span className="h-px flex-1 bg-brand-purple/40" />
        <span>Linked to 2 requirements</span>
      </div>
    </div>
  );
}

function QuestionsVisual() {
  return (
    <div className="flex h-32 flex-col justify-center gap-2.5">
      <div className="self-start rounded-2xl rounded-bl-sm bg-brand-bg px-3.5 py-2 text-xs text-brand-deep shadow-sm">
        Which payment gateway would you prefer?
      </div>
      <div className="self-end rounded-2xl rounded-br-sm bg-brand-purple px-3.5 py-2 text-xs text-white shadow-sm">
        We&apos;d prefer Stripe.
      </div>
      <div className="self-start rounded-full bg-brand-lime/40 px-3 py-1 text-[11px] font-semibold text-brand-deep">
        Priority: High
      </div>
    </div>
  );
}

function BriefVisual() {
  return (
    <div className="flex h-32 gap-4">
      <div className="flex-1 rounded-xl border border-brand-deep/10 bg-white p-3 shadow-sm">
        <div className="h-2.5 w-2/3 rounded bg-brand-deep/80" />
        <div className="mt-3 space-y-2">
          <div className="h-1.5 w-full rounded bg-brand-deep/10" />
          <div className="h-1.5 w-11/12 rounded bg-brand-deep/10" />
          <div className="h-1.5 w-4/5 rounded bg-brand-deep/10" />
        </div>
        <div className="mt-3 h-1.5 w-1/2 rounded bg-brand-violet/60" />
        <div className="mt-2 h-1.5 w-2/5 rounded bg-brand-violet/60" />
      </div>
      <div className="flex flex-col justify-end gap-1.5 text-[11px] text-brand-deep/70">
        <span className="rounded bg-status-confirmed/15 px-2 py-0.5 text-status-confirmed">Objectives</span>
        <span className="rounded bg-brand-violet/15 px-2 py-0.5 text-brand-purple">Deliverables</span>
        <span className="rounded bg-status-unclear/20 px-2 py-0.5 text-[#A16207]">Pending</span>
      </div>
    </div>
  );
}

function CollaborationVisual() {
  return (
    <div className="flex h-32 items-center justify-between gap-2">
      <div className="w-20 rounded-xl border border-brand-deep/10 bg-white p-2.5 text-[10px] text-brand-deep/70 shadow-sm">
        <div className="mb-2 h-1.5 w-10 rounded bg-brand-purple/70" />
        Client review
      </div>
      <div className="flex flex-1 flex-col items-center gap-1">
        <span className="h-px w-full bg-gradient-to-r from-brand-violet to-brand-lime" />
        <span className="rounded-full bg-status-confirmed/15 px-2 py-0.5 text-[10px] font-semibold text-status-confirmed">
          Approved
        </span>
      </div>
      <div className="w-20 rounded-xl border border-brand-deep/10 bg-brand-deep p-2.5 text-[10px] text-white/80 shadow-sm">
        <div className="mb-2 h-1.5 w-10 rounded bg-brand-lime" />
        Team brief
      </div>
    </div>
  );
}

/* ---------- Feature data ---------- */

type Feature = {
  title: string;
  description: string;
  visual: ReactNode;
  wide?: boolean;
};

const FEATURES: Feature[] = [
  {
    title: "AI Requirement Extraction",
    description:
      "Transform unstructured client conversations into organized functional, non-functional, technical and design requirements.",
    visual: <ExtractionVisual />,
    wide: true,
  },
  {
    title: "Intelligent Classification",
    description:
      "Categorize requirements into Confirmed, Unclear and Missing to establish a reliable understanding of project scope.",
    visual: <ClassificationVisual />,
  },
  {
    title: "Evidence-Based Gap Detection",
    description: "Connect extracted requirements and AI findings to the original client statements.",
    visual: <EvidenceVisual />,
  },
  {
    title: "Smart Clarification Questions",
    description: "Generate relevant, prioritized questions to resolve uncertainties before development begins.",
    visual: <QuestionsVisual />,
  },
  {
    title: "Structured Project Briefs",
    description: "Convert validated requirements into organized, editable project documentation.",
    visual: <BriefVisual />,
    wide: true,
  },
  {
    title: "Client Collaboration",
    description:
      "Share briefs, receive clarification responses, track changes and obtain explicit project-scope approval.",
    visual: <CollaborationVisual />,
  },
];

export function Features() {
  const ref = useRef<HTMLElement>(null);

  useGSAP(
    () => {
      if (prefersReducedMotion()) return;
      const cards = gsap.utils.toArray<HTMLElement>(".feature-card", ref.current);
      if (cards.length === 0) return;

      let played = false;
      const reveal = () => {
        if (played) return;
        played = true;
        gsap.to(cards, {
          opacity: 1,
          y: 0,
          duration: 0.9,
          ease: "power3.out",
          stagger: 0.12,
          overwrite: "auto",
        });
      };

      gsap.set(cards, { opacity: 0, y: 56 });

      ScrollTrigger.create({
        trigger: ref.current,
        start: "top 85%",
        end: "bottom 10%",
        onEnter: reveal,
        onEnterBack: reveal,
      });

      const rect = ref.current?.getBoundingClientRect();
      if (rect && rect.top <= window.innerHeight * 0.85 && rect.bottom >= 0) {
        reveal();
      }
    },
    { scope: ref },
  );

  return (
    <section id="features" ref={ref} className="relative px-6 py-28 md:px-12 lg:px-24">
      <div className="mx-auto max-w-7xl">
        <div className="max-w-3xl">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-brand-lime">Features</p>
          <h2 className="mt-4 font-heading text-[clamp(2.25rem,4.5vw,3.5rem)] font-bold leading-[1.08] tracking-tight text-white drop-shadow-[0_4px_24px_rgba(22,11,44,0.55)]">
            Not just AI-generated briefs. Intelligent requirement understanding.
          </h2>
          <p className="mt-6 max-w-2xl text-base leading-relaxed text-white/85 md:text-lg">
            BriefReady goes beyond summarizing client messages. It identifies what is clear, exposes what is uncertain and
            helps teams make informed project decisions.
          </p>
        </div>

        <div className="mt-16 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feature, index) => (
            <article
              key={feature.title}
              className={cn(
                "feature-card group relative overflow-hidden rounded-3xl border border-white/25 bg-white/90 p-7 text-brand-deep shadow-[0_24px_50px_-30px_rgba(22,11,44,0.55)] backdrop-blur-md transition duration-500 hover:-translate-y-1 hover:shadow-[0_30px_60px_-30px_rgba(109,40,217,0.45)]",
                feature.wide && "lg:col-span-2",
                index % 2 === 1 && "md:translate-y-6 lg:translate-y-0",
              )}
            >
              <div className="pointer-events-none absolute -right-16 -top-16 h-40 w-40 rounded-full bg-gradient-to-br from-brand-violet/25 to-brand-lime/10 blur-2xl transition duration-500 group-hover:scale-125" />
              <div className="relative">
                <p className="font-heading text-sm font-semibold text-brand-purple">
                  Feature {String(index + 1).padStart(2, "0")}
                </p>
                <h3 className="mt-2 font-heading text-[22px] font-semibold leading-snug">{feature.title}</h3>
                <p className="mt-3 text-sm leading-relaxed text-brand-deep/70 md:text-[15px]">{feature.description}</p>
                <div className="mt-6">{feature.visual}</div>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
