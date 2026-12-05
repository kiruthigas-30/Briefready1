"use client";

import { ClarificationCenter } from "./clarification-center";
import { BriefPreview } from "./brief-preview";
import { RequestPanel } from "./request-panel";
import { RequirementList } from "./requirement-list";
import { useDemoState } from "./use-demo-state";
import { cn } from "@/lib/utils";

export function DemoWorkspace() {
  const demo = useDemoState();

  return (
    <section id="demo" aria-labelledby="demo-heading" className="relative px-6 py-28 md:px-12 lg:px-24">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-brand-violet/40 to-transparent" />

      <div className="mx-auto max-w-7xl">
        <div className="max-w-3xl">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-brand-purple">Live demo</p>
          <h2 id="demo-heading" className="mt-4 font-heading text-[clamp(2.25rem,4.5vw,3.5rem)] font-bold leading-[1.08] tracking-tight">
            Experience clarity in action.
          </h2>
          <p className="mt-6 max-w-2xl text-base leading-relaxed text-brand-deep/70 md:text-lg">
            See how a simple client request becomes a structured, evidence-backed project brief.
          </p>
        </div>

        <div role="group" aria-label="Requirement counts" className="mt-10 grid grid-cols-3 gap-3 md:gap-5">
          <Stat label="Confirmed" value={demo.counts.confirmed} tone="confirmed" />
          <Stat label="Unclear" value={demo.counts.unclear} tone="unclear" />
          <Stat label="Missing" value={demo.counts.missing} tone="missing" />
        </div>

        <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_1.1fr]">
          <div className="space-y-6">
            <RequestPanel selected={demo.selected} />
            <ClarificationCenter demo={demo} />
          </div>
          <RequirementList demo={demo} />
        </div>

        <BriefPreview items={demo.items} />
      </div>
    </section>
  );
}

function Stat({ label, value, tone }: { label: string; value: number; tone: "confirmed" | "unclear" | "missing" }) {
  const styles = {
    confirmed: "text-status-confirmed bg-status-confirmed/10",
    unclear: "text-[#A16207] bg-status-unclear/15",
    missing: "text-status-missing bg-status-missing/10",
  }[tone];

  return (
    <div className={cn("rounded-2xl p-4 md:p-6", styles)}>
      <p className="text-xs font-semibold uppercase tracking-wider md:text-sm">{label}</p>
      <p className="mt-1 font-heading text-3xl font-bold md:text-4xl" aria-live="polite">
        {value}
      </p>
    </div>
  );
}
