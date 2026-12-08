"use client";

import { CheckCircle2, Gauge, Lightbulb } from "lucide-react";
import { cn } from "@/lib/utils";
import type { DemoState } from "./use-demo-state";

function ScoreBar({
  label,
  score,
  explanation,
  tone,
}: {
  label: string;
  score: number;
  explanation: string;
  tone: "confirmed" | "unclear" | "purple";
}) {
  const pct = Math.max(0, Math.min(100, Math.round(score * 100)));
  const barColor =
    tone === "confirmed"
      ? "bg-status-confirmed"
      : tone === "unclear"
        ? "bg-status-unclear"
        : "bg-brand-purple";

  return (
    <div className="rounded-2xl bg-brand-bg/75 p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-brand-deep/75">
          {label}
        </span>
        <span className="font-heading text-lg font-bold text-brand-deep">{pct}%</span>
      </div>
      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-brand-deep/10">
        <div className={cn("h-full rounded-full transition-all", barColor)} style={{ width: `${pct}%` }} />
      </div>
      <p className="mt-2 text-xs leading-relaxed text-brand-deep/70">{explanation}</p>
    </div>
  );
}

/**
 * Displays Clarity, Completeness, and Testability quality metrics derived from actual
 * saved project requirements, ambiguities, conflicts, and acceptance criteria.
 */
export function QualityScoresCard({ demo }: { demo: DemoState }) {
  const qm = demo.qualityMetrics;
  if (!qm) return null;

  const clarity = qm.clarity_score ?? 0;
  const completeness = qm.completeness_score ?? 0;
  const testability = qm.testability_score ?? 0;
  const actions = qm.improvement_actions ?? [];

  return (
    <section
      aria-labelledby="quality-scores-heading"
      className="rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-7"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Gauge className="h-5 w-5 text-brand-purple" aria-hidden="true" />
          <h3 id="quality-scores-heading" className="font-heading text-lg font-semibold">
            Requirement quality scores
          </h3>
        </div>
        <span className="rounded-full bg-brand-bg px-3 py-1 text-[11px] font-medium text-brand-deep/65">
          Calculated from {demo.items.length} saved requirement(s)
        </span>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <ScoreBar
          label="Clarity"
          score={clarity}
          tone={clarity >= 0.75 ? "confirmed" : "unclear"}
          explanation={
            qm.clarity_explanation ??
            `${qm.ambiguity_count ?? demo.ambiguities.filter((a) => a.resolution_status === "open").length} open ambiguity item(s) and ${demo.counts.unclear} unclear requirement(s).`
          }
        />
        <ScoreBar
          label="Completeness"
          score={completeness}
          tone={completeness >= 0.75 ? "confirmed" : "purple"}
          explanation={
            qm.completeness_explanation ??
            `${demo.counts.confirmed} confirmed out of ${demo.items.length} requirements (${demo.counts.missing} missing).`
          }
        />
        <ScoreBar
          label="Testability"
          score={testability}
          tone={testability >= 0.75 ? "confirmed" : "unclear"}
          explanation={
            qm.testability_explanation ??
            "Measures confirmed requirements and verifiable acceptance criteria coverage."
          }
        />
      </div>

      {actions.length > 0 && (
        <div className="mt-4 rounded-2xl border border-brand-violet/25 bg-brand-violet/5 p-4 text-xs">
          <p className="flex items-center gap-1.5 font-semibold text-brand-purple">
            <Lightbulb className="h-4 w-4" aria-hidden="true" />
            What to improve next
          </p>
          <ul className="mt-2 space-y-1.5 text-brand-deep/80">
            {actions.map((action) => (
              <li key={action} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand-purple" aria-hidden="true" />
                <span>{action}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
