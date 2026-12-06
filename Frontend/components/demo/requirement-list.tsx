"use client";

import { AlertCircle, CheckCircle2, CircleHelp, Clock3, Quote } from "lucide-react";
import { cn } from "@/lib/utils";
import type { DemoFilter, DemoRequirement, DemoState } from "./use-demo-state";
import type { Classification } from "@/lib/sample-data";

const FILTERS: { value: DemoFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "confirmed", label: "Confirmed" },
  { value: "unclear", label: "Unclear" },
  { value: "missing", label: "Missing" },
];

const STATUS_META: Record<Classification, { label: string; text: string; dot: string; Icon: typeof CheckCircle2 }> = {
  confirmed: { label: "Confirmed", text: "text-status-confirmed", dot: "bg-status-confirmed", Icon: CheckCircle2 },
  unclear: { label: "Unclear", text: "text-[#A16207]", dot: "bg-status-unclear", Icon: CircleHelp },
  missing: { label: "Missing", text: "text-status-missing", dot: "bg-status-missing", Icon: AlertCircle },
};

type RequirementListProps = {
  demo: DemoState;
};

export function RequirementList({ demo }: RequirementListProps) {
  return (
    <section aria-labelledby="requirements-heading" className="rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-7">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h3 id="requirements-heading" className="font-heading text-lg font-semibold">
          AI-extracted requirements
        </h3>
        <div role="tablist" aria-label="Filter requirements" className="inline-flex rounded-full bg-brand-bg p-1">
          {FILTERS.map((tab) => {
            const active = demo.filter === tab.value;
            return (
              <button
                key={tab.value}
                role="tab"
                type="button"
                aria-selected={active}
                onClick={() => demo.setFilter(tab.value)}
                className={cn(
                  "rounded-full px-3.5 py-1.5 text-xs font-semibold transition",
                  active ? "bg-brand-deep text-white shadow" : "text-brand-deep/60 hover:text-brand-deep",
                )}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      <ul className="mt-6 space-y-2.5">
        {demo.visibleItems.map((item) => (
          <RequirementRow key={item.id} item={item} active={demo.selected.id === item.id} onSelect={() => demo.setSelectedId(item.id)} />
        ))}
        {demo.visibleItems.length === 0 && (
          <li className="rounded-xl bg-brand-bg p-4 text-sm text-brand-deep/60">No requirements in this category.</li>
        )}
      </ul>

      <RequirementDetail demo={demo} />
    </section>
  );
}

function RequirementRow({ item, active, onSelect }: { item: DemoRequirement; active: boolean; onSelect: () => void }) {
  const meta = STATUS_META[item.status];
  return (
    <li>
      <button
        type="button"
        onClick={onSelect}
        aria-pressed={active}
        className={cn(
          "flex w-full items-center justify-between gap-4 rounded-2xl border p-4 text-left transition",
          active ? "border-brand-purple/40 bg-brand-violet/10" : "border-brand-deep/10 bg-white hover:border-brand-violet/40",
        )}
      >
        <span className="min-w-0">
          <span className="block truncate text-sm font-semibold">{item.title}</span>
          <span className="mt-0.5 block text-xs text-brand-deep/55">{item.category}</span>
        </span>
        <span className="flex shrink-0 items-center gap-2">
          {item.pendingReview && (
            <span className="inline-flex items-center gap-1 rounded-full bg-brand-violet/15 px-2.5 py-1 text-[11px] font-semibold text-brand-purple">
              <Clock3 className="h-3 w-3" aria-hidden="true" /> Pending review
            </span>
          )}
          <span className={cn("inline-flex items-center gap-1.5 text-xs font-semibold", meta.text)}>
            <span className={cn("h-2 w-2 rounded-full", meta.dot)} aria-hidden="true" />
            {meta.label}
          </span>
        </span>
      </button>
    </li>
  );
}

function RequirementDetail({ demo }: { demo: DemoState }) {
  const item = demo.selected;
  const meta = STATUS_META[item.status];
  const Icon = meta.Icon;

  return (
    <div key={item.id} className="mt-6 animate-[fadeUp_0.4s_ease-out] rounded-2xl bg-brand-bg p-5">
      <div className="flex items-start gap-3">
        <Icon className={cn("mt-0.5 h-5 w-5 shrink-0", meta.text)} aria-hidden="true" />
        <div className="min-w-0">
          <p className="font-heading text-base font-semibold">{item.title}</p>
          <p className="mt-1.5 text-sm leading-relaxed text-brand-deep/75">{item.explanation}</p>
        </div>
      </div>

      <div className="mt-4 flex gap-3 rounded-xl bg-white p-3.5 text-xs leading-relaxed text-brand-deep/70">
        <Quote className="mt-0.5 h-4 w-4 shrink-0 text-brand-purple" aria-hidden="true" />
        <p>
          <span className="font-semibold text-brand-deep">Evidence: </span>
          {item.evidence}
        </p>
      </div>

      {item.answer && (
        <div className="mt-4 rounded-xl border border-brand-violet/30 bg-white p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-brand-purple">Client response</p>
          <p className="mt-1.5 text-sm leading-relaxed text-brand-deep/85">&ldquo;{item.answer}&rdquo;</p>
          {item.pendingReview ? (
            <button
              type="button"
              onClick={() => demo.confirmRevision(item.id)}
              className="mt-3 rounded-full bg-brand-deep px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-purple"
            >
              Confirm revised requirement
            </button>
          ) : (
            <p className="mt-2 text-xs font-semibold text-status-confirmed">Revised requirement confirmed.</p>
          )}
        </div>
      )}
    </div>
  );
}
