"use client";

import { useState } from "react";
import {
  Activity,
  Archive,
  ArchiveRestore,
  FolderPlus,
  Loader2,
  Pencil,
  Trash2,
  Users,
} from "lucide-react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { ClarificationCenter } from "./clarification-center";
import { BriefPreview } from "./brief-preview";
import { QualityScoresCard } from "./quality-scores-card";
import { RequestPanel } from "./request-panel";
import { RequirementList } from "./requirement-list";
import { useDemoState } from "./use-demo-state";
import { cn } from "@/lib/utils";

const ROLE_OPTIONS = [
  "Project Manager",
  "Business Analyst",
  "Freelancer",
  "Development Team",
  "Client",
];

export function DemoWorkspace() {
  return <WorkspaceContent showHeader />;
}

export function WorkspaceContent({ showHeader = true }: { showHeader?: boolean }) {
  const demo = useDemoState();
  const { openAuth } = useAuthModal();
  const [creatingProject, setCreatingProject] = useState(false);
  const [editingProject, setEditingProject] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [showTeamPanel, setShowTeamPanel] = useState(false);
  const [showOverviewPanel, setShowOverviewPanel] = useState(false);

  const [projectName, setProjectName] = useState("");
  const [projectDescription, setProjectDescription] = useState("");
  const [projectOrgId, setProjectOrgId] = useState<string>("");

  const [editProjectName, setEditProjectName] = useState("");
  const [editProjectDescription, setEditProjectDescription] = useState("");

  const [orgName, setOrgName] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("Development Team");
  const [latestInviteToken, setLatestInviteToken] = useState<string | null>(null);
  const [acceptTokenDraft, setAcceptTokenDraft] = useState("");
  const [collabEmail, setCollabEmail] = useState("");
  const [collabRole, setCollabRole] = useState("Development Team");

  const submitNewProject = async () => {
    if (projectName.trim().length < 2) return;
    const orgId = projectOrgId ? Number(projectOrgId) : null;
    const created = await demo.createProject(projectName.trim(), projectDescription.trim(), orgId);
    if (created) {
      setProjectName("");
      setProjectDescription("");
      setProjectOrgId("");
      setCreatingProject(false);
    }
  };

  const startEditingProject = () => {
    if (!demo.activeProject) return;
    setEditProjectName(demo.activeProject.project_name);
    setEditProjectDescription(demo.activeProject.project_description);
    setEditingProject((v) => !v);
  };

  const submitEditProject = async () => {
    if (!demo.activeProject || editProjectName.trim().length < 2) return;
    const ok = await demo.editProject(
      demo.activeProject.id,
      editProjectName.trim(),
      editProjectDescription.trim(),
    );
    if (ok) {
      setEditingProject(false);
    }
  };

  const submitCreateOrg = async () => {
    if (orgName.trim().length < 2) return;
    const created = await demo.createOrganization(orgName.trim());
    if (created) {
      setOrgName("");
    }
  };

  const submitOrgInvite = async () => {
    const org = demo.organizations[0];
    if (!org || !inviteEmail.trim()) return;
    const res = await demo.inviteOrgMember(org.id, inviteEmail.trim(), inviteRole);
    if (res) {
      setInviteEmail("");
      setLatestInviteToken(res.invite_token ?? null);
    }
  };

  const submitAcceptInvite = async () => {
    if (acceptTokenDraft.trim().length < 16) return;
    const member = await demo.acceptInviteToken(acceptTokenDraft.trim());
    if (member) {
      setAcceptTokenDraft("");
    }
  };

  const submitAddCollaborator = async () => {
    if (!collabEmail.trim()) return;
    const member = await demo.addCollaborator(collabEmail.trim(), collabRole);
    if (member) {
      setCollabEmail("");
    }
  };

  return (
    <section
      id={showHeader ? "demo" : "freelancer-workspace"}
      aria-labelledby={showHeader ? "demo-heading" : "freelancer-workspace-heading"}
      className={cn(
        "relative px-6 md:px-12 lg:px-24",
        showHeader ? "py-28" : "pb-24 pt-6",
      )}
    >
      {showHeader && (
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-white/25 to-transparent" />
      )}

      <div className="mx-auto max-w-7xl">
        {showHeader && (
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
        )}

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
                    disabled={demo.isLoadingWorkspace || demo.isSaving || demo.isAnalyzing}
                    value={demo.activeProjectId ?? ""}
                    onChange={(e) => {
                      setConfirmingDelete(false);
                      setEditingProject(false);
                      void demo.selectProject(Number(e.target.value));
                    }}
                    className="rounded-xl border border-brand-deep/15 bg-brand-bg px-3.5 py-2 text-sm font-medium text-brand-deep outline-none focus:border-brand-purple disabled:opacity-60"
                  >
                    {demo.projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.project_name} ({p.project_status})
                      </option>
                    ))}
                  </select>
                ) : (
                  <span className="text-sm text-brand-deep/65">No matching projects</span>
                )}
                {demo.activeProject?.effective_role && demo.activeProject.effective_role !== "owner" && (
                  <span className="rounded-full bg-brand-violet/15 px-2.5 py-0.5 text-[11px] font-semibold text-brand-purple">
                    Role: {demo.activeProject.effective_role}
                  </span>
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
                <button
                  type="button"
                  onClick={() => setShowTeamPanel((v) => !v)}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full border px-3 py-2 text-xs font-semibold transition",
                    showTeamPanel
                      ? "border-brand-purple bg-brand-violet/15 text-brand-purple"
                      : "border-brand-deep/15 text-brand-deep/75 hover:border-brand-purple",
                  )}
                >
                  <Users className="h-3.5 w-3.5" aria-hidden="true" />
                  Team ({demo.projectMembers.length})
                </button>
                <button
                  type="button"
                  onClick={() => setShowOverviewPanel((v) => !v)}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full border px-3 py-2 text-xs font-semibold transition",
                    showOverviewPanel
                      ? "border-brand-purple bg-brand-violet/15 text-brand-purple"
                      : "border-brand-deep/15 text-brand-deep/75 hover:border-brand-purple",
                  )}
                >
                  <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                  Activity
                </button>
                {demo.activeProject && (
                  <>
                    <button
                      type="button"
                      disabled={demo.isSaving}
                      onClick={startEditingProject}
                      aria-label="Edit active project"
                      className="inline-flex items-center gap-1 rounded-full border border-brand-deep/15 px-3 py-2 text-xs font-semibold text-brand-deep/75 transition hover:border-brand-purple"
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" /> Edit
                    </button>
                    {demo.activeProject.project_status === "archived" ? (
                      <button
                        type="button"
                        disabled={demo.isSaving}
                        onClick={() => void demo.unarchiveProject(demo.activeProject!.id)}
                        className="inline-flex items-center gap-1 rounded-full border border-brand-deep/15 px-3 py-2 text-xs font-semibold text-brand-deep/75 transition hover:border-brand-purple"
                      >
                        <ArchiveRestore className="h-3.5 w-3.5" aria-hidden="true" /> Unarchive
                      </button>
                    ) : (
                      <button
                        type="button"
                        disabled={demo.isSaving}
                        onClick={() => void demo.archiveProject(demo.activeProject!.id)}
                        className="inline-flex items-center gap-1 rounded-full border border-brand-deep/15 px-3 py-2 text-xs font-semibold text-brand-deep/75 transition hover:border-brand-purple"
                      >
                        <Archive className="h-3.5 w-3.5" aria-hidden="true" /> Archive
                      </button>
                    )}
                    {confirmingDelete ? (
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
                    )}
                  </>
                )}
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-brand-deep/10 pt-3">
              <input
                type="search"
                value={demo.projectSearch}
                onChange={(e) => demo.setProjectSearch(e.target.value)}
                placeholder="Filter projects..."
                aria-label="Filter projects"
                className="min-w-[180px] flex-1 rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-3 py-1.5 text-xs outline-none focus:border-brand-purple"
              />
              <select
                value={demo.projectStatusFilter}
                onChange={(e) => demo.setProjectStatusFilter(e.target.value)}
                aria-label="Filter projects by status"
                className="rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-2.5 py-1.5 text-xs outline-none focus:border-brand-purple"
              >
                <option value="all">All statuses</option>
                <option value="draft">Draft</option>
                <option value="analysed">Analysed</option>
                <option value="clarifying">Clarifying</option>
                <option value="brief_ready">Brief ready</option>
                <option value="archived">Archived</option>
              </select>
              <select
                value={demo.projectSortBy}
                onChange={(e) =>
                  demo.setProjectSortBy(e.target.value as "updated_at" | "created_at" | "project_name")
                }
                aria-label="Sort projects"
                className="rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-2.5 py-1.5 text-xs outline-none focus:border-brand-purple"
              >
                <option value="updated_at">Sort: Recently updated</option>
                <option value="created_at">Sort: Created date</option>
                <option value="project_name">Sort: Name (A-Z)</option>
              </select>
              <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-brand-deep/75">
                <input
                  type="checkbox"
                  checked={demo.includeArchived}
                  onChange={(e) => demo.setIncludeArchived(e.target.checked)}
                  className="rounded border-brand-deep/25 accent-brand-purple"
                />
                Show archived
              </label>
            </div>

            {editingProject && demo.activeProject && (
              <div className="mt-4 grid gap-3 border-t border-brand-deep/10 pt-4 sm:grid-cols-[1fr_1.4fr_auto]">
                <input
                  type="text"
                  value={editProjectName}
                  onChange={(e) => setEditProjectName(e.target.value)}
                  placeholder="Edit project name"
                  aria-label="Edit project name"
                  className="rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-3.5 py-2 text-sm outline-none focus:border-brand-purple"
                />
                <input
                  type="text"
                  value={editProjectDescription}
                  onChange={(e) => setEditProjectDescription(e.target.value)}
                  placeholder="Edit project description"
                  aria-label="Edit project description"
                  className="rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-3.5 py-2 text-sm outline-none focus:border-brand-purple"
                />
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={demo.isSaving || editProjectName.trim().length < 2}
                    onClick={() => void submitEditProject()}
                    className="rounded-xl bg-brand-purple px-4 py-2 text-xs font-semibold text-white disabled:opacity-45"
                  >
                    Save
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingProject(false)}
                    className="rounded-xl border border-brand-deep/15 px-3 py-2 text-xs font-semibold text-brand-deep/75"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}

            {(creatingProject || (demo.hasLoadedProjects && demo.projects.length === 0 && !demo.isLoadingWorkspace && !demo.projectSearch && demo.projectStatusFilter === "all")) && (
              <div className="mt-4 grid gap-3 border-t border-brand-deep/10 pt-4 sm:grid-cols-[1fr_1.2fr_auto_auto]">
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
                {demo.organizations.length > 0 && (
                  <select
                    value={projectOrgId}
                    onChange={(e) => setProjectOrgId(e.target.value)}
                    aria-label="Organization workspace"
                    className="rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-3 py-2 text-xs outline-none focus:border-brand-purple"
                  >
                    <option value="">Personal workspace</option>
                    {demo.organizations.map((org) => (
                      <option key={org.id} value={org.id}>
                        Org: {org.name}
                      </option>
                    ))}
                  </select>
                )}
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

            {showTeamPanel && (
              <div className="mt-4 grid gap-4 border-t border-brand-deep/10 pt-4 md:grid-cols-2">
                <div className="space-y-3 rounded-xl bg-brand-bg/60 p-3.5 text-xs">
                  <p className="font-semibold uppercase tracking-wider text-brand-purple">
                    Organization &amp; Invitations
                  </p>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={orgName}
                      onChange={(e) => setOrgName(e.target.value)}
                      placeholder="New organization name..."
                      className="flex-1 rounded-lg border border-brand-deep/15 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-brand-purple"
                    />
                    <button
                      type="button"
                      disabled={demo.isSaving || orgName.trim().length < 2}
                      onClick={() => void submitCreateOrg()}
                      className="rounded-lg bg-brand-purple px-3 py-1.5 font-semibold text-white disabled:opacity-45"
                    >
                      Create org
                    </button>
                  </div>
                  {demo.organizations.length > 0 && (
                    <div className="space-y-2">
                      <p className="text-brand-deep/75">
                        Active org: <span className="font-semibold">{demo.organizations[0].name}</span> (
                        {demo.organizations[0].member_count} members)
                      </p>
                      <div className="flex flex-wrap gap-2">
                        <input
                          type="email"
                          value={inviteEmail}
                          onChange={(e) => setInviteEmail(e.target.value)}
                          placeholder="Invite member email..."
                          className="min-w-[160px] flex-1 rounded-lg border border-brand-deep/15 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-brand-purple"
                        />
                        <select
                          value={inviteRole}
                          onChange={(e) => setInviteRole(e.target.value)}
                          className="rounded-lg border border-brand-deep/15 bg-white px-2 py-1.5 text-xs"
                        >
                          {ROLE_OPTIONS.map((r) => (
                            <option key={r} value={r}>
                              {r}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          disabled={demo.isSaving || !inviteEmail.trim()}
                          onClick={() => void submitOrgInvite()}
                          className="rounded-lg bg-brand-deep px-3 py-1.5 font-semibold text-white disabled:opacity-45"
                        >
                          Invite
                        </button>
                      </div>
                      {latestInviteToken && (
                        <p className="break-all rounded-lg bg-white p-2 font-mono text-[11px] text-brand-deep/80">
                          Invite token: {latestInviteToken}
                        </p>
                      )}
                    </div>
                  )}
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={acceptTokenDraft}
                      onChange={(e) => setAcceptTokenDraft(e.target.value)}
                      placeholder="Paste invitation token to join..."
                      className="flex-1 rounded-lg border border-brand-deep/15 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-brand-purple"
                    />
                    <button
                      type="button"
                      disabled={demo.isSaving || acceptTokenDraft.trim().length < 16}
                      onClick={() => void submitAcceptInvite()}
                      className="rounded-lg border border-brand-deep/15 bg-white px-3 py-1.5 font-semibold text-brand-deep"
                    >
                      Join
                    </button>
                  </div>
                </div>

                <div className="space-y-3 rounded-xl bg-brand-bg/60 p-3.5 text-xs">
                  <p className="font-semibold uppercase tracking-wider text-brand-purple">
                    Project Collaborators {demo.activeProject ? `· ${demo.activeProject.project_name}` : ""}
                  </p>
                  {demo.activeProject ? (
                    <>
                      <div className="flex flex-wrap gap-2">
                        <input
                          type="email"
                          value={collabEmail}
                          onChange={(e) => setCollabEmail(e.target.value)}
                          placeholder="Registered user email..."
                          className="min-w-[160px] flex-1 rounded-lg border border-brand-deep/15 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-brand-purple"
                        />
                        <select
                          value={collabRole}
                          onChange={(e) => setCollabRole(e.target.value)}
                          className="rounded-lg border border-brand-deep/15 bg-white px-2 py-1.5 text-xs"
                        >
                          {ROLE_OPTIONS.map((r) => (
                            <option key={r} value={r}>
                              {r}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          disabled={demo.isSaving || !collabEmail.trim()}
                          onClick={() => void submitAddCollaborator()}
                          className="rounded-lg bg-brand-purple px-3 py-1.5 font-semibold text-white disabled:opacity-45"
                        >
                          Share
                        </button>
                      </div>
                      {demo.projectMembers.length > 0 ? (
                        <ul className="space-y-1.5">
                          {demo.projectMembers.map((member) => (
                            <li
                              key={member.user_id}
                              className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5"
                            >
                              <span>
                                <span className="font-semibold">{member.full_name || member.email}</span>{" "}
                                <span className="text-brand-deep/60">({member.role})</span>
                              </span>
                              <button
                                type="button"
                                onClick={() => void demo.removeCollaborator(member.user_id)}
                                className="font-semibold text-status-missing hover:underline"
                              >
                                Revoke
                              </button>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-brand-deep/60">No external collaborators added yet.</p>
                      )}
                    </>
                  ) : (
                    <p className="text-brand-deep/60">Select or create a project to manage collaborators.</p>
                  )}
                </div>
              </div>
            )}

            {showOverviewPanel && (
              <div className="mt-4 grid gap-4 border-t border-brand-deep/10 pt-4 md:grid-cols-2">
                <div className="rounded-xl bg-brand-bg/60 p-3.5 text-xs">
                  <p className="font-semibold uppercase tracking-wider text-brand-purple">
                    Workspace Summary
                  </p>
                  {demo.dashboard ? (
                    <div className="mt-2 grid grid-cols-3 gap-2">
                      <div className="rounded-lg bg-white p-2">
                        <p className="text-brand-deep/55">Active projects</p>
                        <p className="font-heading text-base font-bold">{demo.dashboard.active_projects}</p>
                      </div>
                      <div className="rounded-lg bg-white p-2">
                        <p className="text-brand-deep/55">Confirmed reqs</p>
                        <p className="font-heading text-base font-bold text-status-confirmed">
                          {demo.dashboard.confirmed_requirements}
                        </p>
                      </div>
                      <div className="rounded-lg bg-white p-2">
                        <p className="text-brand-deep/55">Open issues</p>
                        <p className="font-heading text-base font-bold text-[#A16207]">
                          {demo.dashboard.open_ambiguities +
                            demo.dashboard.open_conflicts +
                            demo.dashboard.pending_clarifications}
                        </p>
                      </div>
                    </div>
                  ) : (
                    <p className="mt-2 text-brand-deep/60">Loading workspace metrics...</p>
                  )}
                </div>

                <div className="rounded-xl bg-brand-bg/60 p-3.5 text-xs">
                  <p className="font-semibold uppercase tracking-wider text-brand-purple">
                    Recent Project Activity
                  </p>
                  {demo.projectActivity.length > 0 ? (
                    <ul className="mt-2 max-h-28 space-y-1 overflow-y-auto">
                      {demo.projectActivity.slice(0, 6).map((act) => (
                        <li key={act.id} className="rounded-lg bg-white px-2.5 py-1.5 text-brand-deep/80">
                          <span className="font-semibold text-brand-purple">{act.action}</span> · {act.summary}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-brand-deep/60">No activity entries recorded for this project yet.</p>
                  )}
                </div>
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

        <div
          role="group"
          aria-label="Requirement counts"
          className={cn(
            "grid gap-3 md:gap-5",
            showHeader ? "mt-10" : "mt-6",
            demo.counts.assumption > 0 ? "grid-cols-2 sm:grid-cols-4" : "grid-cols-3",
          )}
        >
          <Stat label="Confirmed" value={demo.counts.confirmed} tone="confirmed" />
          <Stat label="Unclear" value={demo.counts.unclear} tone="unclear" />
          <Stat label="Missing" value={demo.counts.missing} tone="missing" />
          {demo.counts.assumption > 0 && (
            <Stat label="Assumptions" value={demo.counts.assumption} tone="assumption" />
          )}
        </div>

        <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_1.1fr]">
          <div className="space-y-6">
            <RequestPanel demo={demo} />
            <ClarificationCenter demo={demo} />
          </div>
          <RequirementList demo={demo} />
        </div>

        <div className="mt-6">
          <QualityScoresCard demo={demo} />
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
  tone: "confirmed" | "unclear" | "missing" | "assumption";
}) {
  const styles = {
    confirmed: "text-status-confirmed border-status-confirmed/25 bg-white/90",
    unclear: "text-[#A16207] border-status-unclear/35 bg-white/90",
    missing: "text-status-missing border-status-missing/25 bg-white/90",
    assumption: "text-brand-purple border-brand-purple/25 bg-white/90",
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
