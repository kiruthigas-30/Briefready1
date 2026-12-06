import { SAMPLE_CLIENT_REQUEST } from "@/lib/sample-data";
import type { DemoRequirement } from "./use-demo-state";

const MARK_CLASS: Record<DemoRequirement["status"], string> = {
  confirmed: "bg-status-confirmed/20 text-brand-deep ring-status-confirmed/60",
  unclear: "bg-status-unclear/25 text-brand-deep ring-status-unclear/70",
  missing: "bg-status-missing/15 text-brand-deep ring-status-missing/60",
};

/** Renders the original client request, highlighting the selected requirement's source phrase. */
export function RequestPanel({ selected }: { selected: DemoRequirement }) {
  const phrase = selected.highlight;
  const index = phrase ? SAMPLE_CLIENT_REQUEST.indexOf(phrase) : -1;

  return (
    <section aria-labelledby="request-heading" className="rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-7">
      <div className="flex items-center justify-between">
        <h3 id="request-heading" className="font-heading text-lg font-semibold">
          Original client request
        </h3>
        <span className="rounded-full bg-brand-bg px-3 py-1 text-[11px] font-medium text-brand-deep/60">Email · 2 min ago</span>
      </div>

      <p className="mt-5 text-[15px] leading-8 text-brand-deep/85" aria-live="polite">
        {index >= 0 && phrase ? (
          <>
            {SAMPLE_CLIENT_REQUEST.slice(0, index)}
            <mark
              className={`rounded px-1 ring-2 transition-colors duration-300 ${MARK_CLASS[selected.status]}`}
            >
              {phrase}
            </mark>
            {SAMPLE_CLIENT_REQUEST.slice(index + phrase.length)}
          </>
        ) : (
          SAMPLE_CLIENT_REQUEST
        )}
      </p>

      <p className="mt-5 rounded-xl bg-brand-bg p-3 text-xs leading-relaxed text-brand-deep/70">
        {phrase ? (
          <>
            Highlighted: <span className="font-semibold text-brand-deep">{selected.title}</span>
          </>
        ) : (
          <>
            No direct phrase for <span className="font-semibold text-brand-deep">{selected.title}</span>. This gap comes
            from what the request leaves out.
          </>
        )}
      </p>
    </section>
  );
}
