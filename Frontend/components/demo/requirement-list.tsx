"use client";

import { useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  CircleHelp,
  Clock3,
  Pencil,
  Plus,
  Quote,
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
];

const STATUS_META: Record<
  Classification,
  { label: string; text: string; dot: string; Icon: typeof CheckCircle2 }
> = {
  confirmed: {
    label: "Confirmed",
    text: "text-status-confirmed",
    dot: "bg-status-confirmed",
    Icon: CheckCircle2,
  },
  unclear: {
    label: "Unclear",
    text: "text-[#A16207]",
    dot: "bg-status-unclear",
    Icon: CircleHelp,
  },
  missing: {
    label: "Missing",
    text: "text-status-missing",
    dot: "bg-status-missing",
    Icon: AlertCircle,
  },
};

type RequirementListProps = {
  demo: DemoState;
};

export function RequirementList({ demo }: RequirementListProps) {
  const [addingReq, setAddingReq] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newPriority, setNewPriority] = useState<"high" | "medium" | "low">("medium");
  const [newCategory, setNewCategory] = useState("Functional");

  const submitNewRequirement = async () => {
    if (!newTitle.trim() || !newDesc.trim()) return;
    await demo.addRequirement({
      requirement_title: newTitle.trim(),
      requirement_description: newDesc.trim(),
      priority: newPriority,
      category: newCategory,
    });
    setNewTitle("");
    setNewDesc("");
    setAddingReq(false);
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
              : "No requirements in this category."}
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
              <p className="flex items-center gap-1.5 font-semibold text-status-missing">
                <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                Requirement conflict detected ({conflict.severity})
              </p>
              <p className="mt-1 font-medium text-brand-deep">{conflict.conflicting_statement}</p>
              <p className="mt-1 text-brand-deep/75">{conflict.explanation}</p>
            </div>
          ))}
          {demo.ambiguities.slice(0, 3).map((amb) => (
            <div
              key={amb.id}
              className="rounded-2xl border border-status-unclear/35 bg-status-unclear/10 p-4 text-xs"
            >
              <p className="font-semibold text-[#A16207]">
                Ambiguity ({amb.resolution_status}) · {amb.severity}
              </p>
              <p className="mt-1 font-medium text-brand-deep">&ldquo;{amb.ambiguous_statement}&rdquo;</p>
              <p className="mt-1 text-brand-deep/75">{amb.explanation}</p>
            </div>
          ))}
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
          <span className="mt-0.5 block text-xs text-brand-deep/55">
            {item.category}
            {item.priority ? ` · ${item.priority} priority` : ""}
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

  const startEdit = () => {
    setEditTitle(item.title);
    setEditDescription(item.explanation);
    setEditing(true);
  };

  const saveEdit = async () => {
    if (!item.backendId || editTitle.trim().length < 2 || editDescription.trim().length < 3) return;
    await demo.updateRequirementDetails(item.backendId, {
      requirement_title: editTitle.trim(),
      requirement_description: editDescription.trim(),
    });
    setEditing(false);
  };

  return (
    <div key={item.id} className="mt-6 animate-[fadeUp_0.4s_ease-out] rounded-2xl bg-brand-bg p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <Icon className={cn("mt-0.5 h-5 w-5 shrink-0", meta.text)} aria-hidden="true" />
          <div className="min-w-0">
            <p className="font-heading text-base font-semibold">{item.title}</p>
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

      <div className="mt-4 flex gap-3 rounded-xl bg-white p-3.5 text-xs leading-relaxed text-brand-deep/70">
        <Quote className="mt-0.5 h-4 w-4 shrink-0 text-brand-purple" aria-hidden="true" />
        <p>
          <span className="font-semibold text-brand-deep">Evidence: </span>
          {item.evidence}
        </p>
      </div>

      {demo.isAuthenticated && item.backendId && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <label htmlFor="req-priority" className="font-medium text-brand-deep/70">
              Priority:
            </label>
            <select
              id="req-priority"
              value={item.priority ?? "medium"}
              onChange={(e) =>
                void demo.updateRequirementPriority(
                  item.backendId!,
                  e.target.value as "high" | "medium" | "low",
                )
              }
              className="rounded-lg border border-brand-deep/15 bg-white px-2.5 py-1 text-xs font-medium text-brand-deep"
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
              Confirm revised requirement
            </button>
          ) : (
            <p className="mt-2 text-xs font-semibold text-status-confirmed">
              Revised requirement confirmed.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
