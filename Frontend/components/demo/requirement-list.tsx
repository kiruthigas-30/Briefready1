"use client";

import { useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  CircleHelp,
  Clock3,
  History,
  MessageSquarePlus,
  Pencil,
  Plus,
  Quote,
  Sparkles,
  Trash2,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { DemoFilter, DemoRequirement, DemoState } from "./use-demo-state";
import type { Classification } from "@/lib/sample-data";

const FILTERS: { value: DemoFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "confirmed", label: "Confirmed" },
  { value: "unclear", label: "Unclear" },
  { value: "missing", label: "Missing" },
  { value: "assumption", label: "Assumptions" },
];

const STATUS_META: Record<
  Classification,
  { label: string; badge: string; text: string; dot: string; Icon: typeof CheckCircle2 }
> = {
  confirmed: {
    label: "Confirmed",
    badge: "CONFIRMED",
    text: "text-status-confirmed",
    dot: "bg-status-confirmed",
    Icon: CheckCircle2,
  },
  unclear: {
    label: "Unclear",
    badge: "UNCLEAR",
    text: "text-[#A16207]",
    dot: "bg-status-unclear",
    Icon: CircleHelp,
  },
  missing: {
    label: "Missing",
    badge: "MISSING",
    text: "text-status-missing",
    dot: "bg-status-missing",
    Icon: AlertCircle,
  },
  assumption: {
    label: "Assumption",
    badge: "ASSUMPTION",
    text: "text-brand-purple",
    dot: "bg-brand-purple",
    Icon: Sparkles,
  },
};

type RequirementListProps = {
  demo: DemoState;
};

export function RequirementList({ demo }: RequirementListProps) {
  const [addingReq, setAddingReq] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newCriteria, setNewCriteria] = useState("");
  const [newPriority, setNewPriority] = useState<"high" | "medium" | "low">("medium");
  const [newCategory, setNewCategory] = useState("Functional");
  const [resolvingAmbId, setResolvingAmbId] = useState<number | null>(null);
  const [ambNoteDraft, setAmbNoteDraft] = useState("");
  const [ambConfirmReq, setAmbConfirmReq] = useState(true);

  useEffect(() => {
    setAddingReq(false);
    setNewTitle("");
    setNewDesc("");
    setNewCriteria("");
    setResolvingAmbId(null);
    setAmbNoteDraft("");
  }, [demo.activeProjectId, demo.isAuthenticated]);

  const submitNewRequirement = async () => {
    if (!newTitle.trim() || !newDesc.trim() || demo.isSaving) return;
    const acceptance_criteria = newCriteria
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    const ok = await demo.addRequirement({
      requirement_title: newTitle.trim(),
      requirement_description: newDesc.trim(),
      priority: newPriority,
      category: newCategory,
      acceptance_criteria,
    });
    if (ok) {
      setNewTitle("");
      setNewDesc("");
      setNewCriteria("");
      setAddingReq(false);
    }
  };

  return (
    <section
      aria-labelledby="requirements-heading"
      className="rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-7"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h3 id="requirements-heading" className="font-heading text-lg font-semibold">
            AI-extracted requirements
          </h3>
          {demo.isAuthenticated && demo.activeProject && (
            <button
              type="button"
              onClick={() => setAddingReq((v) => !v)}
              className="inline-flex items-center gap-1 rounded-full border border-brand-deep/15 px-2.5 py-1 text-[11px] font-semibold text-brand-deep transition hover:border-brand-purple"
            >
              <Plus className="h-3 w-3" aria-hidden="true" /> Add
            </button>
          )}
        </div>
        <div role="tablist" aria-label="Filter requirements" className="inline-flex flex-wrap rounded-full bg-brand-bg p-1">
          {FILTERS.filter((tab) => tab.value !== "assumption" || demo.isAuthenticated).map((tab) => {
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

      {demo.isAuthenticated && demo.items.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <input
            type="search"
            value={demo.reqSearch}
            onChange={(e) => demo.setReqSearch(e.target.value)}
            placeholder="Search requirements..."
            aria-label="Search requirements"
            className="min-w-[150px] flex-1 rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-3 py-1.5 text-xs outline-none focus:border-brand-purple"
          />
          <select
            value={demo.reqCategory}
            onChange={(e) => demo.setReqCategory(e.target.value)}
            aria-label="Filter requirements by category"
            className="rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-2.5 py-1.5 text-xs outline-none focus:border-brand-purple"
          >
            <option value="all">All categories</option>
            {demo.categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
          <select
            value={demo.reqPriority}
            onChange={(e) => demo.setReqPriority(e.target.value as "all" | "high" | "medium" | "low")}
            aria-label="Filter requirements by priority"
            className="rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-2.5 py-1.5 text-xs outline-none focus:border-brand-purple"
          >
            <option value="all">All priorities</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
      )}

      {addingReq && demo.isAuthenticated && (
        <div className="mt-4 space-y-2 rounded-2xl bg-brand-bg p-4">
          <input
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="Requirement title"
            className="w-full rounded-xl border border-brand-deep/15 bg-white px-3 py-2 text-sm outline-none focus:border-brand-purple"
          />
          <textarea
            rows={2}
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
            placeholder="Requirement description"
            className="w-full rounded-xl border border-brand-deep/15 bg-white px-3 py-2 text-sm outline-none focus:border-brand-purple"
          />
          <textarea
            rows={2}
            value={newCriteria}
            onChange={(e) => setNewCriteria(e.target.value)}
            placeholder="Acceptance criteria (optional, one per line)"
            className="w-full rounded-xl border border-brand-deep/15 bg-white px-3 py-2 text-xs outline-none focus:border-brand-purple"
          />
          <div className="flex flex-wrap gap-2">
            <select
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
              className="rounded-xl border border-brand-deep/15 bg-white px-3 py-1.5 text-xs"
            >
              <option value="Functional">Functional</option>
              <option value="Non-functional">Non-functional</option>
              <option value="Integration">Integration</option>
              <option value="Security">Security</option>
              <option value="Commercial">Commercial</option>
            </select>
            <select
              value={newPriority}
              onChange={(e) => setNewPriority(e.target.value as "high" | "medium" | "low")}
              className="rounded-xl border border-brand-deep/15 bg-white px-3 py-1.5 text-xs"
            >
              <option value="high">High priority</option>
              <option value="medium">Medium priority</option>
              <option value="low">Low priority</option>
            </select>
            <button
              type="button"
              disabled={demo.isSaving || !newTitle.trim() || !newDesc.trim()}
              onClick={() => void submitNewRequirement()}
              className="rounded-full bg-brand-purple px-4 py-1.5 text-xs font-semibold text-white disabled:opacity-40"
            >
              Save
            </button>
          </div>
        </div>
      )}

      <ul className="mt-6 space-y-2.5">
        {demo.visibleItems.map((item) => (
          <RequirementRow
            key={item.id}
            item={item}
            active={demo.selected?.id === item.id}
            onSelect={() => demo.setSelectedId(item.id)}
          />
        ))}
        {demo.visibleItems.length === 0 && (
          <li className="rounded-xl bg-brand-bg p-4 text-sm text-brand-deep/60">
            {demo.isAuthenticated && demo.items.length === 0
              ? "No requirements extracted yet. Submit a client request on the left to analyse it."
              : "No requirements match the current filters."}
          </li>
        )}
      </ul>

      {demo.selected && <RequirementDetail key={demo.selected.id} demo={demo} item={demo.selected} />}

      {demo.isAuthenticated && (demo.conflicts.length > 0 || demo.ambiguities.length > 0) && (
        <div className="mt-5 space-y-3">
          {demo.conflicts.map((conflict) => (
            <div
              key={conflict.id}
              className="rounded-2xl border border-status-missing/25 bg-status-missing/5 p-4 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="flex items-center gap-1.5 font-semibold text-status-missing">
                  <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                  Conflict ({conflict.resolution_status}) · {conflict.severity}
                </p>
                {conflict.resolution_status === "open" && (
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      disabled={demo.isSaving}
                      onClick={() => void demo.resolveConflict(conflict.id, "resolved")}
                      className="rounded-full bg-brand-deep px-2.5 py-1 text-[11px] font-semibold text-white"
                    >
                      Resolve
                    </button>
                    <button
                      type="button"
                      disabled={demo.isSaving}
                      onClick={() => void demo.resolveConflict(conflict.id, "dismissed")}
                      className="rounded-full border border-brand-deep/15 bg-white px-2.5 py-1 text-[11px] font-semibold text-brand-deep"
                    >
                      Dismiss
                    </button>
                  </div>
                )}
              </div>
              <p className="mt-1 font-medium text-brand-deep">{conflict.conflicting_statement}</p>
              <p className="mt-1 text-brand-deep/75">{conflict.explanation}</p>
            </div>
          ))}
          {demo.ambiguities.map((amb) => {
            const isResolving = resolvingAmbId === amb.id;
            return (
              <div
                key={amb.id}
                className="rounded-2xl border border-status-unclear/35 bg-status-unclear/10 p-4 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold text-[#A16207]">
                    Ambiguity ({amb.resolution_status}) · {amb.severity} severity
                  </p>
                  {amb.resolution_status === "open" && (
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        disabled={demo.isSaving}
                        onClick={() => {
                          setResolvingAmbId(isResolving ? null : amb.id);
                          setAmbNoteDraft(amb.resolution_note ?? "");
                          setAmbConfirmReq(true);
                        }}
                        className="rounded-full bg-brand-purple px-2.5 py-1 text-[11px] font-semibold text-white"
                      >
                        {isResolving ? "Cancel" : "Resolve"}
                      </button>
                      <button
                        type="button"
                        disabled={demo.isSaving}
                        onClick={() => {
                          setResolvingAmbId(null);
                          void demo.resolveAmbiguity(amb.id, "dismissed");
                        }}
                        className="rounded-full border border-brand-deep/15 bg-white px-2.5 py-1 text-[11px] font-semibold text-brand-deep"
                      >
                        Dismiss
                      </button>
                    </div>
                  )}
                </div>
                <p className="mt-1.5 font-medium text-brand-deep">&ldquo;{amb.ambiguous_statement}&rdquo;</p>
                <p className="mt-1 text-brand-deep/75">{amb.explanation}</p>
                {amb.suggested_clarification && amb.resolution_status === "open" && (
                  <p className="mt-1 text-[11px] text-brand-purple">
                    Suggested question: {amb.suggested_clarification}
                  </p>
                )}

                {isResolving && amb.resolution_status === "open" && (
                  <div className="mt-3 space-y-2 rounded-xl bg-white p-3">
                    <label htmlFor={`amb-note-${amb.id}`} className="block font-semibold text-brand-deep">
                      Enter missing clarification details
                    </label>
                    <textarea
                      id={`amb-note-${amb.id}`}
                      rows={2}
                      value={ambNoteDraft}
                      onChange={(e) => setAmbNoteDraft(e.target.value)}
                      placeholder={amb.suggested_clarification || "Specify concrete threshold, date, or decision..."}
                      className="w-full rounded-lg border border-brand-deep/15 px-3 py-2 text-xs outline-none focus:border-brand-purple"
                    />
                    {amb.requirement_id && (
                      <label className="inline-flex cursor-pointer items-center gap-1.5 text-[11px] text-brand-deep/75">
                        <input
                          type="checkbox"
                          checked={ambConfirmReq}
                          onChange={(e) => setAmbConfirmReq(e.target.checked)}
                          className="rounded border-brand-deep/25 accent-brand-purple"
                        />
                        Update linked requirement &amp; confirm status (preserves prior status in history)
                      </label>
                    )}
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={demo.isSaving || ambNoteDraft.trim().length < 2}
                        onClick={async () => {
                          const ok = await demo.resolveAmbiguity(amb.id, "resolved", ambNoteDraft.trim(), {
                            updateLinkedRequirement: Boolean(amb.requirement_id),
                            confirmRequirement: ambConfirmReq,
                          });
                          if (ok) {
                            setResolvingAmbId(null);
                            setAmbNoteDraft("");
                          }
                        }}
                        className="rounded-full bg-brand-purple px-3.5 py-1.5 text-[11px] font-semibold text-white disabled:opacity-45"
                      >
                        Save clarification &amp; resolve
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}

function RequirementRow({
  item,
  active,
  onSelect,
}: {
  item: DemoRequirement;
  active: boolean;
  onSelect: () => void;
}) {
  const meta = STATUS_META[item.status];
  return (
    <li>
      <button
        type="button"
        onClick={onSelect}
        aria-pressed={active}
        className={cn(
          "flex w-full items-center justify-between gap-4 rounded-2xl border p-4 text-left transition",
          active
            ? "border-brand-purple/40 bg-brand-violet/10"
            : "border-brand-deep/10 bg-white hover:border-brand-violet/40",
        )}
      >
        <span className="min-w-0">
          <span className="block truncate text-sm font-semibold">{item.title}</span>
          <span className="mt-0.5 block truncate text-xs text-brand-deep/65">{item.explanation}</span>
          <span className="mt-0.5 block text-[11px] text-brand-deep/55">
            {item.category}
            {item.priority ? ` · ${item.priority} priority` : ""}
            {item.manuallyEdited ? " · Edited" : ""}
          </span>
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

function RequirementDetail({ demo, item }: { demo: DemoState; item: DemoRequirement }) {
  const meta = STATUS_META[item.status];
  const Icon = meta.Icon;
  const [editing, setEditing] = useState(false);
  const [editTitle, setEditTitle] = useState(item.title);
  const [editDescription, setEditDescription] = useState(item.explanation);
  const [editCriteria, setEditCriteria] = useState((item.acceptanceCriteria ?? []).join("\n"));

  const startEdit = () => {
    setEditTitle(item.title);
    setEditDescription(item.explanation);
    setEditCriteria((item.acceptanceCriteria ?? []).join("\n"));
    setEditing(true);
  };

  const saveEdit = async () => {
    if (!item.backendId || demo.isSaving || editTitle.trim().length < 2 || editDescription.trim().length < 3) {
      return;
    }
    const acceptance_criteria = editCriteria
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    const ok = await demo.updateRequirementDetails(item.backendId, {
      requirement_title: editTitle.trim(),
      requirement_description: editDescription.trim(),
      acceptance_criteria,
    });
    if (ok) {
      setEditing(false);
    }
  };

  return (
    <div key={item.id} className="mt-6 animate-[fadeUp_0.4s_ease-out] rounded-2xl bg-brand-bg p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <Icon className={cn("mt-0.5 h-5 w-5 shrink-0", meta.text)} aria-hidden="true" />
          <div className="min-w-0">
            <p className="font-heading text-base font-semibold">
              {item.title}
              {item.manuallyEdited && (
                <span className="ml-2 rounded-full bg-brand-violet/15 px-2 py-0.5 text-[10px] font-semibold text-brand-purple">
                  Protected edit
                </span>
              )}
            </p>
            <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed text-brand-deep/75">
              {item.explanation}
            </p>
          </div>
        </div>
        {demo.isAuthenticated && item.backendId && (
          <div className="flex shrink-0 items-center gap-1">
            <button
              type="button"
              aria-label="Edit requirement"
              disabled={demo.isSaving}
              onClick={startEdit}
              className="rounded-lg p-1.5 text-brand-deep/45 transition hover:bg-white hover:text-brand-purple"
            >
              <Pencil className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              aria-label="Delete requirement"
              disabled={demo.isSaving}
              onClick={() => void demo.deleteRequirement(item.backendId!)}
              className="rounded-lg p-1.5 text-brand-deep/45 transition hover:bg-white hover:text-status-missing"
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        )}
      </div>

      {editing && demo.isAuthenticated && item.backendId && (
        <div className="mt-4 space-y-2 rounded-xl bg-white p-3.5">
          <input
            type="text"
            value={editTitle}
            onChange={(e) => setEditTitle(e.target.value)}
            aria-label="Edit requirement title"
            className="w-full rounded-lg border border-brand-deep/15 px-3 py-1.5 text-sm outline-none focus:border-brand-purple"
          />
          <textarea
            rows={2}
            value={editDescription}
            onChange={(e) => setEditDescription(e.target.value)}
            aria-label="Edit requirement description"
            className="w-full rounded-lg border border-brand-deep/15 px-3 py-1.5 text-sm outline-none focus:border-brand-purple"
          />
          <textarea
            rows={2}
            value={editCriteria}
            onChange={(e) => setEditCriteria(e.target.value)}
            aria-label="Edit acceptance criteria"
            placeholder="Acceptance criteria (one per line)"
            className="w-full rounded-lg border border-brand-deep/15 px-3 py-1.5 text-xs outline-none focus:border-brand-purple"
          />
          <div className="flex gap-2">
            <button
              type="button"
              disabled={demo.isSaving || editTitle.trim().length < 2 || editDescription.trim().length < 3}
              onClick={() => void saveEdit()}
              className="rounded-full bg-brand-purple px-3.5 py-1.5 text-xs font-semibold text-white disabled:opacity-45"
            >
              Save changes
            </button>
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="rounded-full border border-brand-deep/15 px-3 py-1.5 text-xs font-semibold text-brand-deep"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {item.acceptanceCriteria && item.acceptanceCriteria.length > 0 && (
        <div className="mt-4 rounded-xl bg-white p-3.5 text-xs text-brand-deep/80">
          <p className="font-semibold text-brand-purple">Acceptance criteria</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-4">
            {item.acceptanceCriteria.map((crit) => (
              <li key={crit}>{crit}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-4 space-y-2.5 rounded-xl bg-white p-3.5 text-xs leading-relaxed text-brand-deep/80">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-brand-deep/10 pb-2">
          <span className={cn("font-semibold", meta.text)}>
            Classification: {meta.badge}
          </span>
          {item.confidenceScore !== undefined && (
            <span className="rounded-full bg-brand-bg px-2.5 py-0.5 font-semibold text-brand-deep">
              Confidence: {Math.round(item.confidenceScore * 100)}%
            </span>
          )}
        </div>
        {item.classificationReason && (
          <p>
            <span className="font-semibold text-brand-deep">Reason for classification: </span>
            {item.classificationReason}
          </p>
        )}
        <div className="flex gap-2.5">
          <Quote className="mt-0.5 h-4 w-4 shrink-0 text-brand-purple" aria-hidden="true" />
          <div className="space-y-1">
            <p>
              <span className="font-semibold text-brand-deep">Original client statement: </span>
              {item.originalStatement ? `"${item.originalStatement}"` : item.evidence}
            </p>
            {item.evidenceSource && (
              <p className="text-[11px] text-brand-deep/60">
                <span className="font-semibold text-brand-deep/80">Evidence source: </span>
                {item.evidenceSource}
              </p>
            )}
          </div>
        </div>
        {item.recommendedClarificationQuestion && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-brand-bg/70 px-3 py-2">
            <p>
              <span className="font-semibold text-brand-purple">Recommended clarification: </span>
              {item.recommendedClarificationQuestion}
            </p>
            {demo.isAuthenticated && item.backendId && (
              <button
                type="button"
                disabled={demo.isSaving}
                onClick={() =>
                  void demo.addClarification(
                    item.recommendedClarificationQuestion!,
                    item.classificationReason ?? `Clarify '${item.title}'`,
                    item.backendId,
                  )
                }
                className="inline-flex items-center gap-1 rounded-full border border-brand-purple/30 bg-white px-2.5 py-1 text-[11px] font-semibold text-brand-purple hover:bg-brand-violet/10"
              >
                <MessageSquarePlus className="h-3 w-3" aria-hidden="true" />
                Add to clarifications
              </button>
            )}
          </div>
        )}
      </div>

      {item.changeHistory && item.changeHistory.length > 0 && (
        <div className="mt-3 rounded-xl bg-white p-3 text-[11px] text-brand-deep/70">
          <p className="flex items-center gap-1 font-semibold text-brand-deep">
            <History className="h-3.5 w-3.5 text-brand-purple" aria-hidden="true" />
            Status &amp; edit history ({item.changeHistory.length})
          </p>
          <ul className="mt-1.5 space-y-1">
            {item.changeHistory.slice(-4).map((entry, idx) => (
              <li key={idx}>
                {String(entry.action ?? "updated")}
                {entry.previous_status ? ` (${String(entry.previous_status)} → ${String(entry.new_status ?? "")})` : ""}
                {entry.resolution_note ? `: ${String(entry.resolution_note)}` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}

      {demo.isAuthenticated && item.backendId && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <label htmlFor="req-priority" className="font-medium text-brand-deep/70">
              Priority:
            </label>
            <select
              id="req-priority"
              disabled={demo.isSaving}
              value={item.priority ?? "medium"}
              onChange={(e) =>
                void demo.updateRequirementPriority(
                  item.backendId!,
                  e.target.value as "high" | "medium" | "low",
                )
              }
              className="rounded-lg border border-brand-deep/15 bg-white px-2.5 py-1 text-xs font-medium text-brand-deep disabled:opacity-50"
            >
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
          {item.status !== "confirmed" && (
            <button
              type="button"
              disabled={demo.isSaving}
              onClick={() => void demo.confirmRevision(item.id)}
              className="rounded-full bg-brand-deep px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-brand-purple disabled:opacity-50"
            >
              Validate &amp; confirm
            </button>
          )}
        </div>
      )}

      {item.answer && (
        <div className="mt-4 rounded-xl border border-brand-violet/30 bg-white p-3.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-brand-purple">
            Client response
          </p>
          <p className="mt-1.5 text-sm leading-relaxed text-brand-deep/85">&ldquo;{item.answer}&rdquo;</p>
          {item.pendingReview ? (
            <button
              type="button"
              disabled={demo.isSaving}
              onClick={() => void demo.confirmRevision(item.id)}
              className="mt-3 rounded-full bg-brand-deep px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-purple"
            >
              Confirm &amp; update requirement
            </button>
          ) : (
            <p className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-status-confirmed">
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Revision approved
            </p>
          )}
        </div>
      )}
    </div>
  );
}
