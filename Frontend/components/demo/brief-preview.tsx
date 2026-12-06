"use client";

import { useState, type ReactNode } from "react";
import { CheckCircle2, Clock3, Download, FileText, Loader2, Pencil } from "lucide-react";
import { PROJECT_BRIEF } from "@/lib/sample-data";
import type { DemoState } from "./use-demo-state";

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
 * Brief preview. In public demo mode, derives functional and pending items from the
 * interactive sample state; when signed in, displays and exports the generated backend brief.
 */
export function BriefPreview({ demo }: { demo: DemoState }) {
  const [editing, setEditing] = useState(false);
  const [overviewDraft, setOverviewDraft] = useState("");
  const [summaryDraft, setSummaryDraft] = useState("");

  const items = demo.items;
  const functional = items.filter(
    (item) => item.category.toLowerCase() === "functional" && item.status === "confirmed",
  );
  const pending = items.filter((item) => item.status !== "confirmed");

  const activeBrief = demo.isAuthenticated ? demo.brief : null;

  const startEditing = () => {
    if (!activeBrief) return;
    setOverviewDraft(activeBrief.project_overview);
    setSummaryDraft(activeBrief.executive_summary);
    setEditing(true);
  };

  const saveEdit = async () => {
    await demo.updateBrief({
      project_overview: overviewDraft,
      executive_summary: summaryDraft,
    });
    setEditing(false);
  };

  return (
    <section
      aria-labelledby="brief-heading"
      className="mt-8 rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-10"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-brand-deep/10 pb-6">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-purple">
            Project brief preview
          </p>
          <h3 id="brief-heading" className="mt-1.5 font-heading text-2xl font-bold">
            {demo.isAuthenticated && demo.activeProject
              ? demo.activeProject.project_name
              : "E-commerce website for a clothing brand"}
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {demo.isAuthenticated && demo.activeProject ? (
            <>
              <button
                type="button"
                disabled={demo.isSaving || demo.items.length === 0}
                onClick={() => void demo.generateBrief()}
                className="inline-flex items-center gap-1.5 rounded-full bg-brand-purple px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-deep disabled:opacity-45"
              >
                {demo.isSaving ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {activeBrief ? "Refresh brief" : "Generate brief"}
              </button>
              {activeBrief && (
                <>
                  <button
                    type="button"
                    onClick={startEditing}
                    className="inline-flex items-center gap-1.5 rounded-full border border-brand-deep/15 px-3.5 py-2 text-xs font-semibold text-brand-deep transition hover:border-brand-purple"
                  >
                    <Pencil className="h-3.5 w-3.5" aria-hidden="true" /> Edit
                  </button>
                  <button
                    type="button"
                    disabled={demo.isExporting}
                    onClick={() => void demo.exportBriefPdf()}
                    className="inline-flex items-center gap-1.5 rounded-full bg-brand-lime px-4 py-2 text-xs font-semibold text-brand-deep transition hover:-translate-y-0.5 disabled:opacity-50"
                  >
                    {demo.isExporting ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    Export PDF
                  </button>
                </>
              )}
            </>
          ) : (
            <span className="rounded-full bg-brand-bg px-3 py-1.5 text-xs font-medium text-brand-deep/60">
              Draft · Frontend sample data
            </span>
          )}
        </div>
      </div>

      {editing && activeBrief && (
        <div className="mt-6 space-y-3 rounded-2xl bg-brand-bg p-4">
          <div>
            <label className="text-xs font-semibold text-brand-deep">Project overview</label>
            <textarea
              rows={2}
              value={overviewDraft}
              onChange={(e) => setOverviewDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-sm outline-none focus:border-brand-purple"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-brand-deep">Executive summary</label>
            <textarea
              rows={2}
              value={summaryDraft}
              onChange={(e) => setSummaryDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-sm outline-none focus:border-brand-purple"
            />
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => void saveEdit()}
              className="rounded-full bg-brand-purple px-4 py-1.5 text-xs font-semibold text-white"
            >
              Save changes
            </button>
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="rounded-full border border-brand-deep/15 bg-white px-3.5 py-1.5 text-xs font-semibold text-brand-deep"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {demo.isAuthenticated ? (
        activeBrief ? (
          <div className="mt-8 grid gap-10 md:grid-cols-2">
            <div className="space-y-8">
              <Block title="Project overview">
                <p>{activeBrief.project_overview}</p>
              </Block>
              <Block title="Executive summary">
                <p>{activeBrief.executive_summary}</p>
              </Block>
              <Block title="Objectives">
                <BulletList items={activeBrief.project_objectives} />
              </Block>
              <Block title="Functional requirements">
                {activeBrief.functional_requirements.length > 0 ? (
                  <BulletList items={activeBrief.functional_requirements} />
                ) : (
                  <p className="text-brand-deep/60">No confirmed functional requirements yet.</p>
                )}
              </Block>
              <Block title="Non-functional requirements">
                {activeBrief.non_functional_requirements.length > 0 ? (
                  <BulletList items={activeBrief.non_functional_requirements} />
                ) : (
                  <p className="text-brand-deep/60">No confirmed non-functional requirements yet.</p>
                )}
              </Block>
            </div>

            <div className="space-y-8">
              <Block title="Scope & assumptions">
                {activeBrief.assumptions.length > 0 ? (
                  <BulletList items={activeBrief.assumptions} />
                ) : (
                  <p className="text-brand-deep/60">No explicit assumptions recorded.</p>
                )}
              </Block>
              <Block title="Unresolved questions">
                {activeBrief.unresolved_questions.length > 0 ? (
                  <ul className="space-y-2">
                    {activeBrief.unresolved_questions.map((item) => (
                      <li key={item} className="flex items-start gap-2.5">
                        <Clock3 className="mt-0.5 h-4 w-4 shrink-0 text-status-unclear" aria-hidden="true" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-status-confirmed">All requirements are confirmed.</p>
                )}
              </Block>
              <Block title="Risks & recommendations">
                {activeBrief.risks_and_recommendations.length > 0 ? (
                  <BulletList items={activeBrief.risks_and_recommendations} />
                ) : (
                  <p className="text-brand-deep/60">No unresolved risks recorded.</p>
                )}
              </Block>
            </div>
          </div>
        ) : (
          <p className="mt-6 rounded-2xl bg-brand-bg p-5 text-sm text-brand-deep/65">
            Analyse a client request and click <span className="font-semibold text-brand-deep">Generate brief</span> to compile your structured project brief and export it as a PDF.
          </p>
        )
      ) : (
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
                        {item.pendingReview && (
                          <span className="ml-2 text-xs font-semibold text-brand-purple">
                            (awaiting confirmation)
                          </span>
                        )}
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
      )}
    </section>
  );
}
