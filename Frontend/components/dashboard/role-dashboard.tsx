"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  Briefcase,
  CheckCircle2,
  Download,
  FileText,
  FolderKanban,
  Loader2,
  Plus,
  Send,
  Settings,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { EmailVerificationBanner } from "@/components/auth/email-verification-status";
import { FreelancerDashboard } from "@/components/dashboard/freelancer-dashboard";
import {
  ApiRequestError,
  changeUserPassword,
  fetchRoleDashboard,
  updateUserProfile,
  type RoleDashboardPayload,
} from "@/lib/api/auth";
import {
  analyzeProject,
  createProject,
  exportBriefPdf,
  generateBrief,
  submitConversation,
  type AnalysisResultRecord,
} from "@/lib/api/workspace";
import {
  getDashboardPathForRole,
  isClientRole,
  isFreelancerRole,
} from "@/lib/auth-validation";
import { cn } from "@/lib/utils";

type DashboardTab = "projects" | "workflow" | "briefs" | "activity" | "settings";

export function RoleDashboard({ portal }: { portal: "freelancer" | "client" }) {
  if (portal === "freelancer") {
    return <FreelancerDashboard />;
  }
  return <ClientPortalDashboard portal={portal} />;
}

function ClientPortalDashboard({ portal }: { portal: "freelancer" | "client" }) {
  const isFreelancer = portal === "freelancer";
  const router = useRouter();
  const { user, isAuthLoading, setAuthenticatedUser } = useAuthModal();

  const [tab, setTab] = useState<DashboardTab>("projects");
  const [data, setData] = useState<RoleDashboardPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ tone: "success" | "error" | "info"; text: string } | null>(null);

  // Create project / workflow state
  const [projectName, setProjectName] = useState("");
  const [projectDesc, setProjectDesc] = useState("");
  const [requirementText, setRequirementText] = useState("");
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null);
  const [analysisResult, setAnalysisResult] = useState<AnalysisResultRecord | null>(null);
  const [busyAction, setBusyAction] = useState(false);

  // Profile settings state
  const [fullName, setFullName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    try {
      const payload = await fetchRoleDashboard(portal);
      setData(payload);
      setFullName(payload.user.full_name);
      setWorkspaceName(payload.user.workspace_name);
      if (!selectedProjectId && payload.projects.length > 0) {
        setSelectedProjectId(payload.projects[0].id);
      }
    } catch (error) {
      setNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to load dashboard data.",
      });
    } finally {
      setLoading(false);
    }
  }, [portal, selectedProjectId]);

  useEffect(() => {
    if (isAuthLoading) return;
    if (!user) {
      router.replace(isFreelancer ? "/freelancer/login" : "/client/login");
      return;
    }
    const allowed = isFreelancer ? isFreelancerRole(user.role) : isClientRole(user.role);
    if (!allowed) {
      router.replace(getDashboardPathForRole(user.role));
      return;
    }
    void loadDashboard();
  }, [isAuthLoading, user, isFreelancer, router, loadDashboard]);

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectName.trim() || busyAction) return;
    setBusyAction(true);
    setNotice(null);
    try {
      const created = await createProject({
        project_name: projectName.trim(),
        project_description: projectDesc.trim() || "Created from BriefReady dashboard.",
      });
      setSelectedProjectId(created.id);
      if (requirementText.trim()) {
        await submitConversation(created.id, { original_content: requirementText.trim() });
      }
      setProjectName("");
      setProjectDesc("");
      setNotice({ tone: "success", text: `Project "${created.project_name}" created.` });
      await loadDashboard();
    } catch (error) {
      setNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to create project.",
      });
    } finally {
      setBusyAction(false);
    }
  };

  const handleRunWorkflow = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProjectId || !requirementText.trim() || busyAction) {
      setNotice({ tone: "error", text: "Select a project and enter requirements first." });
      return;
    }
    setBusyAction(true);
    setNotice({
      tone: "info",
      text: isFreelancer ? "Running AI requirement analysis..." : "Submitting project requirements...",
    });
    try {
      await submitConversation(selectedProjectId, { original_content: requirementText.trim() });
      if (isFreelancer) {
        const res = await analyzeProject(selectedProjectId, requirementText.trim());
        setAnalysisResult(res);
        setNotice({ tone: "success", text: "Requirement analysis completed." });
      } else {
        setNotice({ tone: "success", text: "Requirements submitted to your project workspace." });
      }
      await loadDashboard();
    } catch (error) {
      setNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to process requirements.",
      });
    } finally {
      setBusyAction(false);
    }
  };

  const handleGenerateBrief = async (projectId: number) => {
    if (busyAction) return;
    setBusyAction(true);
    try {
      await generateBrief(projectId);
      setNotice({ tone: "success", text: "Project brief generated." });
      setTab("briefs");
      await loadDashboard();
    } catch (error) {
      setNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to generate brief.",
      });
    } finally {
      setBusyAction(false);
    }
  };

  const handleExportPdf = async (projectId: number) => {
    try {
      const blob = await exportBriefPdf(projectId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `briefready-project-${projectId}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (error) {
      setNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to export PDF.",
      });
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busyAction) return;
    setBusyAction(true);
    try {
      const updated = await updateUserProfile({
        full_name: fullName.trim(),
        workspace_name: workspaceName.trim(),
      });
      setAuthenticatedUser(updated);
      setNotice({ tone: "success", text: "Profile updated successfully." });
      await loadDashboard();
    } catch (error) {
      setNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to update profile.",
      });
    } finally {
      setBusyAction(false);
    }
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busyAction) return;
    setBusyAction(true);
    try {
      const res = await changeUserPassword({ currentPassword, newPassword, confirmPassword });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setNotice({ tone: "success", text: res.message });
    } catch (error) {
      setNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to change password.",
      });
    } finally {
      setBusyAction(false);
    }
  };

  if (isAuthLoading || loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-brand-bg pt-24">
        <Loader2 className="h-8 w-8 animate-spin text-brand-purple" />
      </div>
    );
  }

  const tabs: { id: DashboardTab; label: string; Icon: typeof FolderKanban }[] = [
    { id: "projects", label: "My Projects", Icon: FolderKanban },
    {
      id: "workflow",
      label: isFreelancer ? "Requirement Analysis" : "Requirement Submission",
      Icon: isFreelancer ? Sparkles : Send,
    },
    { id: "briefs", label: "Project Briefs", Icon: FileText },
    { id: "activity", label: "Recent Activity", Icon: Activity },
    { id: "settings", label: "Profile Settings", Icon: Settings },
  ];

  return (
    <main className="min-h-screen bg-brand-bg px-6 pb-20 pt-28 md:px-12">
      <div className="mx-auto max-w-7xl space-y-8">
        {/* Welcome & Workspace Banner */}
        <section className="rounded-3xl border border-brand-deep/10 bg-white p-6 shadow-sm md:p-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-violet/15 px-3 py-1 text-xs font-semibold text-brand-purple">
                {isFreelancer ? (
                  <>
                    <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
                    Freelancer Workspace
                  </>
                ) : (
                  <>
                    <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                    Client Workspace
                  </>
                )}
              </span>
              <h1 className="mt-3 font-heading text-3xl font-bold tracking-tight text-brand-deep">
                Welcome back, {user.fullName}.
              </h1>
              <p className="mt-1 text-sm text-brand-deep/70">
                {user.workspaceName} · {user.email}
              </p>
            </div>

            <div className="flex gap-3">
              <div className="rounded-2xl bg-brand-bg px-5 py-3 text-center">
                <p className="text-xs font-semibold uppercase tracking-wider text-brand-deep/60">Projects</p>
                <p className="mt-0.5 font-heading text-2xl font-bold text-brand-deep">
                  {data?.stats.total_projects ?? 0}
                </p>
              </div>
              <div className="rounded-2xl bg-brand-bg px-5 py-3 text-center">
                <p className="text-xs font-semibold uppercase tracking-wider text-brand-deep/60">Briefs</p>
                <p className="mt-0.5 font-heading text-2xl font-bold text-brand-purple">
                  {data?.stats.total_briefs ?? 0}
                </p>
              </div>
            </div>
          </div>

          <EmailVerificationBanner variant="light" />
          <nav aria-label="Dashboard sections" className="mt-6 flex flex-wrap gap-2 border-t border-brand-deep/10 pt-5">
            {tabs.map(({ id, label, Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={cn(
                  "inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-semibold transition",
                  tab === id
                    ? "bg-brand-purple text-white shadow-sm"
                    : "bg-brand-bg text-brand-deep/75 hover:text-brand-deep",
                )}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                {label}
              </button>
            ))}
          </nav>
        </section>

        {notice && (
          <div
            role="status"
            className={cn(
              "flex items-center justify-between gap-3 rounded-2xl border px-4 py-3 text-sm",
              notice.tone === "error" && "border-status-missing/30 bg-status-missing/10 text-status-missing",
              notice.tone === "success" && "border-status-confirmed/30 bg-status-confirmed/10 text-status-confirmed",
              notice.tone === "info" && "border-brand-purple/25 bg-brand-violet/15 text-brand-deep",
            )}
          >
            <span className="flex items-center gap-2 font-medium">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              {notice.text}
            </span>
            <button type="button" onClick={() => setNotice(null)} className="text-xs font-semibold hover:underline">
              Dismiss
            </button>
          </div>
        )}

        {/* Tab: My Projects + Create New Project */}
        {tab === "projects" && (
          <div className="grid gap-6 lg:grid-cols-[1fr_1.3fr]">
            <section className="rounded-3xl border border-brand-deep/10 bg-white p-6 shadow-sm">
              <h2 className="font-heading text-lg font-bold">
                {isFreelancer ? "Create New Project" : "Create New Client Project"}
              </h2>
              <form onSubmit={handleCreateProject} className="mt-4 space-y-4">
                <input
                  type="text"
                  required
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  placeholder="Project name (e.g. SaaS Customer Portal)"
                  className="w-full rounded-xl border border-brand-deep/15 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                />
                <textarea
                  rows={3}
                  value={projectDesc}
                  onChange={(e) => setProjectDesc(e.target.value)}
                  placeholder="Short project description or client context"
                  className="w-full resize-none rounded-xl border border-brand-deep/15 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                />
                <button
                  type="submit"
                  disabled={busyAction || !projectName.trim()}
                  className="inline-flex items-center gap-2 rounded-full bg-brand-purple px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-deep disabled:opacity-50"
                >
                  <Plus className="h-4 w-4" /> Create Project
                </button>
              </form>
            </section>

            <section className="rounded-3xl border border-brand-deep/10 bg-white p-6 shadow-sm">
              <h2 className="font-heading text-lg font-bold">My Projects</h2>
              {data && data.projects.length > 0 ? (
                <ul className="mt-4 space-y-3">
                  {data.projects.map((p) => (
                    <li
                      key={p.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-deep/10 p-4"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="font-heading text-base font-semibold">{p.project_name}</p>
                        <p className="mt-0.5 truncate text-xs text-brand-deep/65">{p.project_description}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="rounded-full bg-brand-bg px-2.5 py-1 text-[11px] font-semibold capitalize text-brand-deep/75">
                          {p.project_status}
                        </span>
                        <button
                          type="button"
                          onClick={() => {
                            setSelectedProjectId(p.id);
                            setTab("workflow");
                          }}
                          className="rounded-full bg-brand-deep px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-brand-purple"
                        >
                          {isFreelancer ? "Analyze" : "Submit Req"}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleGenerateBrief(p.id)}
                          className="rounded-full border border-brand-deep/15 px-3.5 py-1.5 text-xs font-semibold hover:border-brand-purple"
                        >
                          Brief
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-4 text-sm text-brand-deep/60">No projects yet. Create your first project on the left.</p>
              )}
            </section>
          </div>
        )}

        {/* Tab: Requirement Analysis (Freelancer) / Requirement Submission (Client) */}
        {tab === "workflow" && (
          <section className="rounded-3xl border border-brand-deep/10 bg-white p-6 shadow-sm md:p-8">
            <h2 className="font-heading text-xl font-bold">
              {isFreelancer ? "Requirement Analysis" : "Requirement Submission"}
            </h2>
            <p className="mt-1 text-sm text-brand-deep/65">
              {isFreelancer
                ? "Analyze unstructured client requests into confirmed, unclear, and missing requirements."
                : "Submit your project requirements and expectations so your workspace stays structured."}
            </p>

            <form onSubmit={handleRunWorkflow} className="mt-5 space-y-4">
              <select
                value={selectedProjectId ?? ""}
                onChange={(e) => setSelectedProjectId(Number(e.target.value) || null)}
                className="w-full rounded-xl border border-brand-deep/15 bg-white px-4 py-3 text-sm outline-none focus:border-brand-purple"
              >
                <option value="">Select a project</option>
                {data?.projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.project_name}
                  </option>
                ))}
              </select>

              <textarea
                rows={5}
                value={requirementText}
                onChange={(e) => setRequirementText(e.target.value)}
                placeholder="Paste client message, scope notes, or project requirements..."
                className="w-full rounded-xl border border-brand-deep/15 p-4 text-sm outline-none focus:border-brand-purple"
              />

              <button
                type="submit"
                disabled={busyAction}
                className="inline-flex items-center gap-2 rounded-full bg-brand-purple px-6 py-3 text-sm font-semibold text-white transition hover:bg-brand-deep disabled:opacity-60"
              >
                {busyAction ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                {isFreelancer ? "Run Requirement Analysis" : "Submit Requirements"}
              </button>
            </form>

            {analysisResult && (
              <div className="mt-6 rounded-2xl bg-brand-bg p-5">
                <p className="text-sm font-semibold text-brand-deep">{analysisResult.project_summary}</p>
                <div className="mt-3 flex flex-wrap gap-3 text-xs font-semibold">
                  <span className="rounded-full bg-status-confirmed/15 px-3 py-1 text-status-confirmed">
                    Confirmed: {analysisResult.counts.confirmed}
                  </span>
                  <span className="rounded-full bg-status-unclear/15 px-3 py-1 text-[#A16207]">
                    Unclear: {analysisResult.counts.unclear}
                  </span>
                  <span className="rounded-full bg-status-missing/15 px-3 py-1 text-status-missing">
                    Missing: {analysisResult.counts.missing}
                  </span>
                </div>
              </div>
            )}
          </section>
        )}

        {/* Tab: Project Briefs */}
        {tab === "briefs" && (
          <section className="rounded-3xl border border-brand-deep/10 bg-white p-6 shadow-sm md:p-8">
            <h2 className="font-heading text-xl font-bold">Project Briefs</h2>
            {data && data.briefs.length > 0 ? (
              <div className="mt-4 grid gap-4 md:grid-cols-2">
                {data.briefs.map((b) => (
                  <article key={b.id} className="rounded-2xl border border-brand-deep/10 p-5">
                    <p className="text-xs font-semibold uppercase tracking-wider text-brand-purple">
                      Project #{b.project_id}
                    </p>
                    <p className="mt-2 text-sm leading-relaxed text-brand-deep/80">
                      {b.project_overview || b.executive_summary || "Structured project brief ready for review."}
                    </p>
                    <button
                      type="button"
                      onClick={() => handleExportPdf(b.project_id)}
                      className="mt-4 inline-flex items-center gap-1.5 rounded-full bg-brand-lime px-4 py-2 text-xs font-semibold text-brand-deep"
                    >
                      <Download className="h-3.5 w-3.5" /> Export PDF
                    </button>
                  </article>
                ))}
              </div>
            ) : (
              <p className="mt-3 text-sm text-brand-deep/60">
                No project briefs generated yet. Open a project to generate its brief.
              </p>
            )}
          </section>
        )}

        {/* Tab: Recent Activity */}
        {tab === "activity" && (
          <section className="rounded-3xl border border-brand-deep/10 bg-white p-6 shadow-sm md:p-8">
            <h2 className="font-heading text-xl font-bold">Recent Activity</h2>
            {data && data.recent_activity.length > 0 ? (
              <ul className="mt-4 space-y-3">
                {data.recent_activity.map((item) => (
                  <li
                    key={item.id}
                    className="flex items-center justify-between rounded-2xl bg-brand-bg px-4 py-3 text-sm"
                  >
                    <span className="font-medium text-brand-deep">{item.title}</span>
                    <span className="text-xs capitalize text-brand-deep/60">{item.status}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-sm text-brand-deep/60">No recent activity recorded yet.</p>
            )}
          </section>
        )}

        {/* Tab: Profile Settings */}
        {tab === "settings" && (
          <div className="grid gap-6 md:grid-cols-2">
            <section className="rounded-3xl border border-brand-deep/10 bg-white p-6 shadow-sm">
              <h2 className="font-heading text-lg font-bold">Profile Settings</h2>
              <form onSubmit={handleSaveProfile} className="mt-4 space-y-4">
                <div>
                  <label className="text-xs font-semibold uppercase tracking-wider text-brand-deep/65">
                    Full Name
                  </label>
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-brand-deep/15 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold uppercase tracking-wider text-brand-deep/65">
                    Workspace Name
                  </label>
                  <input
                    type="text"
                    value={workspaceName}
                    onChange={(e) => setWorkspaceName(e.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-brand-deep/15 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                  />
                </div>
                <button
                  type="submit"
                  disabled={busyAction}
                  className="rounded-full bg-brand-purple px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-deep"
                >
                  Save Profile
                </button>
              </form>
            </section>

            <section className="rounded-3xl border border-brand-deep/10 bg-white p-6 shadow-sm">
              <h2 className="font-heading text-lg font-bold">Change Password</h2>
              <form onSubmit={handleChangePassword} className="mt-4 space-y-4">
                <input
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  placeholder="Current password"
                  className="w-full rounded-xl border border-brand-deep/15 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                />
                <input
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="New password (min 8 chars)"
                  className="w-full rounded-xl border border-brand-deep/15 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                />
                <input
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Confirm new password"
                  className="w-full rounded-xl border border-brand-deep/15 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                />
                <button
                  type="submit"
                  disabled={busyAction}
                  className="rounded-full bg-brand-deep px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-purple"
                >
                  Update Password
                </button>
              </form>
            </section>
          </div>
        )}
      </div>
    </main>
  );
}
