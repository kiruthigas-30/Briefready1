"use client";

import { useEffect, useState, type ReactNode } from "react";
import {
  CheckCircle2,
  Clock3,
  Download,
  FileText,
  History,
  Loader2,
  Pencil,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import type { BriefExportFormat, BriefSectionName } from "@/lib/api/workspace";
import type { DemoState } from "./use-demo-state";

function Block({
  title,
  badge,
  onRegenerate,
  disabled,
  children,
}: {
  title: string;
  badge?: string;
  onRegenerate?: () => void;
  disabled?: boolean;
  children: ReactNode;
}) {
  return (
    <div>
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h4 className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-purple">{title}</h4>
          {badge && (
            <span className="rounded-full bg-brand-violet/15 px-2 py-0.5 text-[10px] font-semibold capitalize text-brand-purple">
              {badge}
            </span>
          )}
        </div>
        {onRegenerate && (
          <button
            type="button"
            disabled={disabled}
            onClick={onRegenerate}
            title={`Regenerate ${title}`}
            className="inline-flex items-center gap-1 text-[11px] font-medium text-brand-deep/55 transition hover:text-brand-purple disabled:opacity-45"
          >
            <RefreshCw className="h-3 w-3" aria-hidden="true" /> Regen
          </button>
        )}
      </div>
      <div className="mt-3 text-sm leading-relaxed text-brand-deep/80">{children}</div>
    </div>
  );
}

function BulletList({ items, emptyText = "None recorded." }: { items: string[]; emptyText?: string }) {
  if (!items || items.length === 0) {
    return <p className="text-brand-deep/60">{emptyText}</p>;
  }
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

const linesToList = (text: string): string[] =>
  text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);

/**
 * Brief preview. In public demo mode, derives functional and pending items from the
 * interactive sample state; when signed in, displays, versions, approves, and exports all 16 sections.
 */
export function BriefPreview({ demo }: { demo: DemoState }) {
  const [editing, setEditing] = useState(false);
  const [showVersions, setShowVersions] = useState(false);
  const [exportFormat, setExportFormat] = useState<BriefExportFormat>("pdf");

  const [overviewDraft, setOverviewDraft] = useState("");
  const [summaryDraft, setSummaryDraft] = useState("");
  const [problemDraft, setProblemDraft] = useState("");
  const [objectivesDraft, setObjectivesDraft] = useState("");
  const [targetUsersDraft, setTargetUsersDraft] = useState("");
  const [scopeDraft, setScopeDraft] = useState("");
  const [outOfScopeDraft, setOutOfScopeDraft] = useState("");
  const [acceptanceDraft, setAcceptanceDraft] = useState("");
  const [implementationDraft, setImplementationDraft] = useState("");
  const [constraintsDraft, setConstraintsDraft] = useState("");
  const [dependenciesDraft, setDependenciesDraft] = useState("");
  const [compareFrom, setCompareFrom] = useState<number>(1);
  const [compareTo, setCompareTo] = useState<number>(2);

  useEffect(() => {
    setEditing(false);
    setShowVersions(false);
  }, [demo.activeProjectId, demo.isAuthenticated]);

  const items = demo.items;
  const functional = items.filter(
    (item) => item.category.toLowerCase() === "functional" && item.status === "confirmed",
  );
  const pending = items.filter((item) => item.status !== "confirmed");

  const activeBrief = demo.isAuthenticated ? demo.brief : null;

  useEffect(() => {
    if (demo.briefVersions.length >= 2) {
      setCompareTo(demo.briefVersions[0].version_number);
      setCompareFrom(demo.briefVersions[1].version_number);
    }
  }, [demo.briefVersions]);

  const startEditing = () => {
    if (!activeBrief || demo.isSaving) return;
    setOverviewDraft(activeBrief.project_overview);
    setSummaryDraft(activeBrief.executive_summary);
    setProblemDraft(activeBrief.problem_statement);
    setObjectivesDraft((activeBrief.project_objectives ?? []).join("\n"));
    setTargetUsersDraft((activeBrief.target_users ?? []).join("\n"));
    setScopeDraft((activeBrief.scope ?? []).join("\n"));
    setOutOfScopeDraft((activeBrief.out_of_scope ?? []).join("\n"));
    setAcceptanceDraft((activeBrief.acceptance_criteria ?? []).join("\n"));
    setImplementationDraft((activeBrief.implementation_considerations ?? []).join("\n"));
    setConstraintsDraft((activeBrief.constraints ?? []).join("\n"));
    setDependenciesDraft((activeBrief.dependencies ?? []).join("\n"));
    setEditing(true);
  };

  const saveEdit = async () => {
    if (demo.isSaving) return;
    const ok = await demo.updateBrief({
      project_overview: overviewDraft,
      executive_summary: summaryDraft,
      problem_statement: problemDraft,
      project_objectives: linesToList(objectivesDraft),
      target_users: linesToList(targetUsersDraft),
      scope: linesToList(scopeDraft),
      out_of_scope: linesToList(outOfScopeDraft),
      acceptance_criteria: linesToList(acceptanceDraft),
      implementation_considerations: linesToList(implementationDraft),
      constraints: linesToList(constraintsDraft),
      dependencies: linesToList(dependenciesDraft),
      expected_version: activeBrief?.version,
    });
    if (ok) {
      setEditing(false);
    }
  };

  const sectionBadge = (sec: BriefSectionName) => activeBrief?.section_sources?.[sec];
  const regen = (sec: BriefSectionName) => () => void demo.regenerateBriefSection(sec);

  return (
    <section
      aria-labelledby="brief-heading"
      className="mt-8 rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-10"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-brand-deep/10 pb-6">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-purple">
              Project brief preview
            </p>
            {activeBrief && (
              <>
                <span className="rounded-full bg-brand-bg px-2.5 py-0.5 text-[11px] font-semibold text-brand-deep">
                  v{activeBrief.version ?? 1}
                </span>
                <span
                  className={
                    activeBrief.approval_status === "approved"
                      ? "rounded-full bg-status-confirmed/15 px-2.5 py-0.5 text-[11px] font-semibold text-status-confirmed"
                      : "rounded-full bg-status-unclear/20 px-2.5 py-0.5 text-[11px] font-semibold text-[#A16207]"
                  }
                >
                  {activeBrief.approval_status === "approved" ? "Approved" : "Draft"}
                </span>
              </>
            )}
          </div>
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
                    disabled={demo.isSaving}
                    onClick={startEditing}
                    className="inline-flex items-center gap-1.5 rounded-full border border-brand-deep/15 px-3.5 py-2 text-xs font-semibold text-brand-deep transition hover:border-brand-purple disabled:opacity-45"
                  >
                    <Pencil className="h-3.5 w-3.5" aria-hidden="true" /> Edit
                  </button>
                  {activeBrief.approval_status !== "approved" && (
                    <button
                      type="button"
                      disabled={demo.isSaving}
                      onClick={() => void demo.approveBrief()}
                      className="inline-flex items-center gap-1.5 rounded-full bg-brand-deep px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-brand-purple disabled:opacity-45"
                    >
                      <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" /> Approve
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => setShowVersions((v) => !v)}
                    className="inline-flex items-center gap-1.5 rounded-full border border-brand-deep/15 px-3.5 py-2 text-xs font-semibold text-brand-deep transition hover:border-brand-purple"
                  >
                    <History className="h-3.5 w-3.5" aria-hidden="true" /> Versions (
                    {demo.briefVersions.length})
                  </button>
                  <select
                    value={exportFormat}
                    onChange={(e) => setExportFormat(e.target.value as BriefExportFormat)}
                    aria-label="Export brief format"
                    className="rounded-full border border-brand-deep/15 bg-white px-3 py-2 text-xs font-semibold text-brand-deep"
                  >
                    <option value="pdf">PDF</option>
                    <option value="docx">DOCX</option>
                    <option value="markdown">Markdown</option>
                  </select>
                  <button
                    type="button"
                    disabled={demo.isExporting}
                    onClick={() => void demo.exportBrief(exportFormat)}
                    className="inline-flex items-center gap-1.5 rounded-full bg-brand-lime px-4 py-2 text-xs font-semibold text-brand-deep transition hover:-translate-y-0.5 disabled:opacity-50"
                  >
                    {demo.isExporting ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    Export {exportFormat.toUpperCase()}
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

      {activeBrief && (activeBrief.incomplete_sections?.length ?? 0) > 0 && (
        <p className="mt-4 rounded-xl bg-status-unclear/15 px-3.5 py-2 text-xs text-[#A16207]">
          Incomplete sections needing details:{" "}
          <span className="font-semibold">{activeBrief.incomplete_sections!.join(", ")}</span>
        </p>
      )}

      {showVersions && activeBrief && (
        <div className="mt-6 space-y-3 rounded-2xl bg-brand-bg p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-semibold uppercase tracking-wider text-brand-purple">
              Brief version history &amp; comparison
            </p>
            {demo.briefVersions.length >= 2 && (
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={compareFrom}
                  onChange={(e) => setCompareFrom(Number(e.target.value))}
                  aria-label="Compare from version"
                  className="rounded-lg border border-brand-deep/15 bg-white px-2 py-1"
                >
                  {demo.briefVersions.map((v) => (
                    <option key={`from-${v.id}`} value={v.version_number}>
                      v{v.version_number}
                    </option>
                  ))}
                </select>
                <span>vs</span>
                <select
                  value={compareTo}
                  onChange={(e) => setCompareTo(Number(e.target.value))}
                  aria-label="Compare to version"
                  className="rounded-lg border border-brand-deep/15 bg-white px-2 py-1"
                >
                  {demo.briefVersions.map((v) => (
                    <option key={`to-${v.id}`} value={v.version_number}>
                      v{v.version_number}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={demo.isSaving}
                  onClick={() => void demo.compareBriefVersions(compareFrom, compareTo)}
                  className="rounded-full bg-brand-purple px-3 py-1 font-semibold text-white"
                >
                  Compare
                </button>
              </div>
            )}
          </div>

          <div className="max-h-40 space-y-1.5 overflow-y-auto">
            {demo.briefVersions.map((ver) => (
              <div
                key={ver.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white px-3 py-2"
              >
                <span>
                  <span className="font-semibold text-brand-purple">v{ver.version_number}</span> ·{" "}
                  {ver.change_note}
                </span>
                <button
                  type="button"
                  disabled={demo.isSaving}
                  onClick={() => void demo.restoreBriefVersion(ver.version_number)}
                  className="rounded-full border border-brand-deep/15 px-3 py-1 text-[11px] font-semibold text-brand-deep hover:border-brand-purple"
                >
                  Restore
                </button>
              </div>
            ))}
          </div>

          {demo.briefDiff && (
            <div className="rounded-xl border border-brand-purple/20 bg-white p-3">
              <p className="font-semibold text-brand-purple">
                Diff v{demo.briefDiff.from_version} -&gt; v{demo.briefDiff.to_version} (
                {demo.briefDiff.changed_count} section(s) changed)
              </p>
              <ul className="mt-2 space-y-1">
                {demo.briefDiff.diffs
                  .filter((d) => d.changed)
                  .map((d) => (
                    <li key={d.section} className="text-brand-deep/80">
                      <span className="font-semibold">{d.label}:</span> updated in v{demo.briefDiff!.to_version}
                    </li>
                  ))}
                {demo.briefDiff.changed_count === 0 && (
                  <li className="text-brand-deep/60">No differences between selected versions.</li>
                )}
              </ul>
            </div>
          )}
        </div>
      )}

      {editing && activeBrief && (
        <div className="mt-6 grid gap-3 rounded-2xl bg-brand-bg p-4 md:grid-cols-2">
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
          <div>
            <label className="text-xs font-semibold text-brand-deep">Problem statement</label>
            <textarea
              rows={2}
              value={problemDraft}
              onChange={(e) => setProblemDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-sm outline-none focus:border-brand-purple"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-brand-deep">Objectives (one per line)</label>
            <textarea
              rows={2}
              value={objectivesDraft}
              onChange={(e) => setObjectivesDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-xs outline-none focus:border-brand-purple"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-brand-deep">Target users (one per line)</label>
            <textarea
              rows={2}
              value={targetUsersDraft}
              onChange={(e) => setTargetUsersDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-xs outline-none focus:border-brand-purple"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-brand-deep">Project scope (one per line)</label>
            <textarea
              rows={2}
              value={scopeDraft}
              onChange={(e) => setScopeDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-xs outline-none focus:border-brand-purple"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-brand-deep">Out of scope (one per line)</label>
            <textarea
              rows={2}
              value={outOfScopeDraft}
              onChange={(e) => setOutOfScopeDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-xs outline-none focus:border-brand-purple"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-brand-deep">Acceptance criteria (one per line)</label>
            <textarea
              rows={2}
              value={acceptanceDraft}
              onChange={(e) => setAcceptanceDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-xs outline-none focus:border-brand-purple"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-brand-deep">
              Implementation considerations (one per line)
            </label>
            <textarea
              rows={2}
              value={implementationDraft}
              onChange={(e) => setImplementationDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-xs outline-none focus:border-brand-purple"
            />
          </div>
          <div>
            <label className="text-xs font-semibold text-brand-deep">Constraints (one per line)</label>
            <textarea
              rows={2}
              value={constraintsDraft}
              onChange={(e) => setConstraintsDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-xs outline-none focus:border-brand-purple"
            />
          </div>
          <div className="md:col-span-2">
            <label className="text-xs font-semibold text-brand-deep">Dependencies (one per line)</label>
            <textarea
              rows={2}
              value={dependenciesDraft}
              onChange={(e) => setDependenciesDraft(e.target.value)}
              className="mt-1 w-full rounded-xl border border-brand-deep/15 bg-white p-2.5 text-xs outline-none focus:border-brand-purple"
            />
          </div>
          <div className="flex gap-2 md:col-span-2">
            <button
              type="button"
              disabled={demo.isSaving}
              onClick={() => void saveEdit()}
              className="rounded-full bg-brand-purple px-4 py-1.5 text-xs font-semibold text-white disabled:opacity-45"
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
              <Block
                title="1. Project overview"
                badge={sectionBadge("project_overview")}
                onRegenerate={regen("project_overview")}
                disabled={demo.isSaving}
              >
                <p>{activeBrief.project_overview}</p>
              </Block>
              <Block
                title="2. Executive summary"
                badge={sectionBadge("executive_summary")}
                onRegenerate={regen("executive_summary")}
                disabled={demo.isSaving}
              >
                <p>{activeBrief.executive_summary}</p>
              </Block>
              <Block
                title="3. Problem statement"
                badge={sectionBadge("problem_statement")}
                onRegenerate={regen("problem_statement")}
                disabled={demo.isSaving}
              >
                <p>{activeBrief.problem_statement}</p>
              </Block>
              <Block
                title="4. Objectives"
                badge={sectionBadge("project_objectives")}
                onRegenerate={regen("project_objectives")}
                disabled={demo.isSaving}
              >
                <BulletList items={activeBrief.project_objectives} />
              </Block>
              <Block
                title="5. Target users"
                badge={sectionBadge("target_users")}
                onRegenerate={regen("target_users")}
                disabled={demo.isSaving}
              >
                <BulletList items={activeBrief.target_users} />
              </Block>
              <Block
                title="6. Functional requirements"
                badge={sectionBadge("functional_requirements")}
                onRegenerate={regen("functional_requirements")}
                disabled={demo.isSaving}
              >
                <BulletList
                  items={activeBrief.functional_requirements}
                  emptyText="No confirmed functional requirements yet."
                />
              </Block>
              <Block
                title="7. Non-functional requirements"
                badge={sectionBadge("non_functional_requirements")}
                onRegenerate={regen("non_functional_requirements")}
                disabled={demo.isSaving}
              >
                <BulletList
                  items={activeBrief.non_functional_requirements}
                  emptyText="No confirmed non-functional requirements yet."
                />
              </Block>
              <Block
                title="8. Acceptance criteria"
                badge={sectionBadge("acceptance_criteria")}
                onRegenerate={regen("acceptance_criteria")}
                disabled={demo.isSaving}
              >
                <BulletList
                  items={activeBrief.acceptance_criteria ?? []}
                  emptyText="No acceptance criteria recorded yet."
                />
              </Block>
            </div>

            <div className="space-y-8">
              <Block
                title="9. Project scope"
                badge={sectionBadge("scope")}
                onRegenerate={regen("scope")}
                disabled={demo.isSaving}
              >
                <BulletList items={activeBrief.scope} emptyText="No confirmed scope items yet." />
              </Block>
              <Block
                title="10. Out-of-scope / deferred"
                badge={sectionBadge("out_of_scope")}
                onRegenerate={regen("out_of_scope")}
                disabled={demo.isSaving}
              >
                <BulletList items={activeBrief.out_of_scope} emptyText="No deferred items." />
              </Block>
              <Block
                title="11. Implementation considerations"
                badge={sectionBadge("implementation_considerations")}
                onRegenerate={regen("implementation_considerations")}
                disabled={demo.isSaving}
              >
                <BulletList items={activeBrief.implementation_considerations ?? []} />
              </Block>
              <Block
                title="12. Assumptions"
                badge={sectionBadge("assumptions")}
                onRegenerate={regen("assumptions")}
                disabled={demo.isSaving}
              >
                <BulletList
                  items={activeBrief.assumptions}
                  emptyText="No explicit assumptions recorded."
                />
              </Block>
              <Block
                title="13. Constraints"
                badge={sectionBadge("constraints")}
                onRegenerate={regen("constraints")}
                disabled={demo.isSaving}
              >
                <BulletList items={activeBrief.constraints} emptyText="No constraints recorded." />
              </Block>
              <Block
                title="14. Dependencies"
                badge={sectionBadge("dependencies")}
                onRegenerate={regen("dependencies")}
                disabled={demo.isSaving}
              >
                <BulletList items={activeBrief.dependencies} emptyText="No dependencies recorded." />
              </Block>
              <Block
                title="15. Unresolved questions"
                badge={sectionBadge("unresolved_questions")}
                onRegenerate={regen("unresolved_questions")}
                disabled={demo.isSaving}
              >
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
              <Block
                title="16. Risks & recommendations"
                badge={sectionBadge("risks_and_recommendations")}
                onRegenerate={regen("risks_and_recommendations")}
                disabled={demo.isSaving}
              >
                <BulletList
                  items={activeBrief.risks_and_recommendations}
                  emptyText="No unresolved risks recorded."
                />
              </Block>
            </div>
          </div>
        ) : (
          <p className="mt-6 rounded-2xl bg-brand-bg p-5 text-sm text-brand-deep/65">
            Analyse a client request and click <span className="font-semibold text-brand-deep">Generate brief</span> to compile your structured 16-section project brief and export it as PDF, DOCX, or Markdown.
          </p>
        )
      ) : (
        <div className="mt-8 grid gap-10 md:grid-cols-2">
          <div className="space-y-8">
            <Block title="Project overview">
              <p>{demo.sampleBrief.overview}</p>
            </Block>
            <Block title="Objectives">
              <BulletList items={demo.sampleBrief.objectives} />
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
              <BulletList items={demo.sampleBrief.nonFunctional} />
            </Block>
          </div>

          <div className="space-y-8">
            <Block title="Deliverables">
              <BulletList items={demo.sampleBrief.deliverables} />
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
          </div>
        </div>
      )}
    </section>
  );
}
