"use client";

import { useState } from "react";
import { FolderPlus, Loader2, Trash2 } from "lucide-react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { ClarificationCenter } from "./clarification-center";
import { BriefPreview } from "./brief-preview";
import { RequestPanel } from "./request-panel";
import { RequirementList } from "./requirement-list";
import { useDemoState } from "./use-demo-state";
import { cn } from "@/lib/utils";

export function DemoWorkspace() {
  const demo = useDemoState();
  const { openAuth } = useAuthModal();
  const [creatingProject, setCreatingProject] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [projectName, setProjectName] = useState("");
  const [projectDescription, setProjectDescription] = useState("");

  const submitNewProject = async () => {
    if (projectName.trim().length < 2) return;
    const created = await demo.createProject(projectName.trim(), projectDescription.trim());
    if (created) {
      setProjectName("");
      setProjectDescription("");
      setCreatingProject(false);
    }
  };

  return (
    <section id="demo" aria-labelledby="demo-heading" className="relative px-6 py-28 md:px-12 lg:px-24">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-white/25 to-transparent" />

      <div className="mx-auto max-w-7xl">
        <div className="max-w-3xl">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-brand-lime">
            {demo.isAuthenticated ? "Project workspace" : "Live demo"}
          </p>
          <h2
            id="demo-heading"
            className="mt-4 font-heading text-[clamp(2.25rem,4.5vw,3.5rem)] font-bold leading-[1.08] tracking-tight text-white drop-shadow-[0_4px_24px_rgba(22,11,44,0.55)]"
          >
            Experience clarity in action.
          </h2>
          <p className="mt-6 max-w-2xl text-base leading-relaxed text-white/85 md:text-lg">
            See how a simple client request becomes a structured, evidence-backed project brief.
          </p>
        </div>

        {demo.isAuthenticated ? (
          <div className="mt-8 rounded-2xl border border-white/25 bg-white/90 p-4 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3">
                <label
                  htmlFor="active-project-select"
                  className="text-xs font-semibold uppercase tracking-wider text-brand-purple"
                >
                  Project
                </label>
                {demo.projects.length > 0 ? (
                  <select
                    id="active-project-select"
                    value={demo.activeProjectId ?? ""}
                    onChange={(e) => {
                      setConfirmingDelete(false);
                      void demo.selectProject(Number(e.target.value));
                    }}
                    className="rounded-xl border border-brand-deep/15 bg-brand-bg px-3.5 py-2 text-sm font-medium text-brand-deep outline-none focus:border-brand-purple"
                  >
                    {demo.projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.project_name} ({p.project_status})
                      </option>
                    ))}
                  </select>
                ) : (
                  <span className="text-sm text-brand-deep/65">No projects yet</span>
                )}
                {demo.isLoadingWorkspace && (
                  <Loader2 className="h-4 w-4 animate-spin text-brand-purple" aria-label="Loading workspace" />
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {demo.analysisProvider !== "none" && (
                  <span
                    title={demo.fallbackReason ?? undefined}
                    className={cn(
                      "rounded-full px-3 py-1 text-[11px] font-medium",
                      demo.analysisFallback
                        ? "bg-status-unclear/20 text-[#A16207]"
                        : "bg-status-confirmed/15 text-status-confirmed",
                    )}
                  >
                    {demo.analysisFallback ? "Fallback" : "AI"}: {demo.analysisProvider} · Runs:{" "}
                    {demo.analysisHistory.length}
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => setCreatingProject((v) => !v)}
                  className="inline-flex items-center gap-1.5 rounded-full bg-brand-purple px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-deep"
                >
                  <FolderPlus className="h-3.5 w-3.5" aria-hidden="true" />
                  New project
                </button>
                {demo.activeProject && (
                  confirmingDelete ? (
                    <span className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={demo.isSaving}
                        onClick={() => {
                          setConfirmingDelete(false);
                          void demo.deleteProject(demo.activeProject!.id);
                        }}
                        className="rounded-full bg-status-missing px-3 py-2 text-xs font-semibold text-white transition hover:opacity-90 disabled:opacity-50"
                      >
                        Confirm delete
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmingDelete(false)}
                        className="rounded-full border border-brand-deep/15 px-3 py-2 text-xs font-semibold text-brand-deep/75"
                      >
                        Cancel
                      </button>
                    </span>
                  ) : (
                    <button
                      type="button"
                      disabled={demo.isSaving}
                      onClick={() => setConfirmingDelete(true)}
                      aria-label="Delete active project"
                      className="inline-flex items-center gap-1 rounded-full border border-brand-deep/15 px-3 py-2 text-xs font-semibold text-brand-deep/70 transition hover:border-status-missing hover:text-status-missing"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" /> Delete
                    </button>
                  )
                )}
              </div>
            </div>

            {(creatingProject || (demo.hasLoadedProjects && demo.projects.length === 0 && !demo.isLoadingWorkspace)) && (
              <div className="mt-4 grid gap-3 border-t border-brand-deep/10 pt-4 sm:grid-cols-[1fr_1.4fr_auto]">
                <input
                  type="text"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  placeholder="Project name (e.g. Clothing E-Commerce MVP)"
                  className="rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-3.5 py-2 text-sm outline-none focus:border-brand-purple"
                />
                <input
                  type="text"
                  value={projectDescription}
                  onChange={(e) => setProjectDescription(e.target.value)}
                  placeholder="Short project description (optional)"
                  className="rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-3.5 py-2 text-sm outline-none focus:border-brand-purple"
                />
                <button
                  type="button"
                  disabled={demo.isSaving || projectName.trim().length < 2}
                  onClick={() => void submitNewProject()}
                  className="rounded-xl bg-brand-lime px-4 py-2 text-xs font-semibold text-brand-deep disabled:opacity-45"
                >
                  Create project
                </button>
              </div>
            )}

            {demo.workspaceError && (
              <p
                role="alert"
                className="mt-3 rounded-xl bg-status-missing/10 px-3.5 py-2 text-xs font-medium text-status-missing"
              >
                {demo.workspaceError}
              </p>
            )}
            {demo.workspaceNotice && (
              <p
                role="status"
                className="mt-3 rounded-xl bg-brand-violet/10 px-3.5 py-2 text-xs font-medium text-brand-deep"
              >
                {demo.workspaceNotice}
              </p>
            )}
          </div>
        ) : (
          <div className="mt-8 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/25 bg-white/90 px-5 py-3.5 text-brand-deep shadow-[0_18px_40px_-24px_rgba(22,11,44,0.5)] backdrop-blur-md">
            <p className="text-sm text-brand-deep/80">
              Exploring the sample workflow. Sign in to create projects, upload files, run AI analysis, and export PDF briefs.
            </p>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => openAuth("login")}
                className="rounded-full border border-brand-deep/15 px-4 py-1.5 text-xs font-semibold text-brand-deep transition hover:border-brand-purple"
              >
                Login
              </button>
              <button
                type="button"
                onClick={() => openAuth("register")}
                className="rounded-full bg-brand-purple px-4 py-1.5 text-xs font-semibold text-white transition hover:bg-brand-deep"
              >
                Create workspace
              </button>
            </div>
          </div>
        )}

        <div role="group" aria-label="Requirement counts" className="mt-10 grid grid-cols-3 gap-3 md:gap-5">
          <Stat label="Confirmed" value={demo.counts.confirmed} tone="confirmed" />
          <Stat label="Unclear" value={demo.counts.unclear} tone="unclear" />
          <Stat label="Missing" value={demo.counts.missing} tone="missing" />
        </div>

        <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_1.1fr]">
          <div className="space-y-6">
            <RequestPanel demo={demo} />
            <ClarificationCenter demo={demo} />
          </div>
          <RequirementList demo={demo} />
        </div>

        <BriefPreview demo={demo} />
      </div>
    </section>
  );
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string;
  value: number;
  tone: "confirmed" | "unclear" | "missing";
}) {
  const styles = {
    confirmed: "text-status-confirmed border-status-confirmed/25 bg-white/90",
    unclear: "text-[#A16207] border-status-unclear/35 bg-white/90",
    missing: "text-status-missing border-status-missing/25 bg-white/90",
  }[tone];

  return (
    <div
      className={cn(
        "rounded-2xl border p-4 shadow-[0_18px_40px_-24px_rgba(22,11,44,0.5)] backdrop-blur-md md:p-6",
        styles,
      )}
    >
      <p className="text-xs font-semibold uppercase tracking-wider md:text-sm">{label}</p>
      <p className="mt-1 font-heading text-3xl font-bold md:text-4xl" aria-live="polite">
        {value}
      </p>
    </div>
  );
}
