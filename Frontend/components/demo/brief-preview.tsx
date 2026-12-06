import type { ReactNode } from "react";
import { CheckCircle2, Clock3 } from "lucide-react";
import { PROJECT_BRIEF } from "@/lib/sample-data";
import type { DemoRequirement } from "./use-demo-state";

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <h4 className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-purple">{title}</h4>
      <div className="mt-3 text-sm leading-relaxed text-brand-deep/80">{children}</div>
    </div>
  );
}

function BulletList({ items }: { items: string[] }) {
  return (
    <ul className="space-y-2">
      {items.map((text) => (
        <li key={text} className="flex gap-2.5">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-confirmed" aria-hidden="true" />
          <span>{text}</span>
        </li>
      ))}
    </ul>
  );
}

/**
 * Brief preview. Functional requirements and pending decisions are derived from
 * the live demo state, so confirming a client response updates the document.
 */
export function BriefPreview({ items }: { items: DemoRequirement[] }) {
  const functional = items.filter((item) => item.category === "Functional" && item.status === "confirmed");
  const pending = items.filter((item) => item.status !== "confirmed");

  return (
    <section aria-labelledby="brief-heading" className="mt-8 rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-10">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-brand-deep/10 pb-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-purple">Project brief preview</p>
          <h3 id="brief-heading" className="mt-1.5 font-heading text-2xl font-bold">
            E-commerce website for a clothing brand
          </h3>
        </div>
        <span className="rounded-full bg-brand-bg px-3 py-1.5 text-xs font-medium text-brand-deep/60">Draft · Frontend sample data</span>
      </div>

      <div className="mt-8 grid gap-10 md:grid-cols-2">
        <div className="space-y-8">
          <Block title="Project overview">
            <p>{PROJECT_BRIEF.overview}</p>
          </Block>
          <Block title="Objectives">
            <BulletList items={PROJECT_BRIEF.objectives} />
          </Block>
          <Block title="Functional requirements">
            {functional.length > 0 ? (
              <ul className="space-y-2">
                {functional.map((item) => (
                  <li key={item.id} className="flex gap-2.5">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-status-confirmed" aria-hidden="true" />
                    <span>{item.title}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-brand-deep/60">No confirmed functional requirements yet.</p>
            )}
          </Block>
          <Block title="Non-functional requirements">
            <BulletList items={PROJECT_BRIEF.nonFunctional} />
          </Block>
        </div>

        <div className="space-y-8">
          <Block title="Deliverables">
            <BulletList items={PROJECT_BRIEF.deliverables} />
          </Block>
          <Block title="Pending decisions">
            {pending.length > 0 ? (
              <ul className="space-y-2">
                {pending.map((item) => (
                  <li key={item.id} className="flex items-start gap-2.5">
                    <Clock3 className="mt-0.5 h-4 w-4 shrink-0 text-status-unclear" aria-hidden="true" />
                    <span>
                      {item.title}
                      {item.pendingReview && <span className="ml-2 text-xs font-semibold text-brand-purple">(awaiting confirmation)</span>}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-status-confirmed">All requirements are confirmed.</p>
            )}
          </Block>
          <Block title="Acceptance criteria">
            <BulletList items={PROJECT_BRIEF.acceptanceCriteria} />
          </Block>
        </div>
      </div>
    </section>
  );
}
