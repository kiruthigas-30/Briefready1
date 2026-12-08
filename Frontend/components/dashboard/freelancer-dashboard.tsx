"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Briefcase, Loader2, Settings, Sparkles } from "lucide-react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { EmailVerificationBanner } from "@/components/auth/email-verification-status";
import { WorkspaceContent } from "@/components/demo/demo-workspace";
import {
  ApiRequestError,
  changeUserPassword,
  updateUserProfile,
} from "@/lib/api/auth";
import {
  getDashboardPathForRole,
  isFreelancerRole,
} from "@/lib/auth-validation";
import { cn } from "@/lib/utils";

type FreelancerTab = "workspace" | "settings";

/**
 * Authenticated Freelancer Dashboard styled directly after the Live Demo
 * requirement-analysis workspace and backed by real MongoDB persistence.
 */
export function FreelancerDashboard() {
  const router = useRouter();
  const { user, isAuthLoading, setAuthenticatedUser } = useAuthModal();
  const [tab, setTab] = useState<FreelancerTab>("workspace");

  // Profile settings state
  const [fullName, setFullName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busyAction, setBusyAction] = useState(false);
  const [notice, setNotice] = useState<{
    tone: "success" | "error";
    text: string;
  } | null>(null);

  useEffect(() => {
    if (isAuthLoading) return;
    if (!user) {
      router.replace("/freelancer/login");
      return;
    }
    if (!isFreelancerRole(user.role)) {
      router.replace(getDashboardPathForRole(user.role));
      return;
    }
    setFullName(user.fullName);
    setWorkspaceName(user.workspaceName);
  }, [isAuthLoading, router, user]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busyAction) return;
    setBusyAction(true);
    setNotice(null);
    try {
      const updated = await updateUserProfile({
        full_name: fullName.trim(),
        workspace_name: workspaceName.trim(),
      });
      setAuthenticatedUser(updated);
      setNotice({ tone: "success", text: "Profile updated successfully." });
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
    setNotice(null);
    try {
      const res = await changeUserPassword({
        currentPassword,
        newPassword,
        confirmPassword,
      });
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

  if (isAuthLoading || !user || !isFreelancerRole(user.role)) {
    return (
      <main className="relative flex min-h-screen items-center justify-center bg-brand-deep pt-24 text-white">
        <Loader2 className="h-8 w-8 animate-spin text-brand-lime" aria-label="Loading workspace" />
      </main>
    );
  }

  return (
    <main className="relative isolate min-h-screen overflow-x-clip bg-brand-deep text-white">
      {/* Original purple floral backdrop matching the Live Demo experience */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 z-0">
        <div
          className="sticky top-0 h-screen w-full bg-brand-deep bg-cover bg-center bg-no-repeat"
          style={{ backgroundImage: "url('/blank-page-bg')" }}
        >
          <div className="absolute inset-0 bg-[#160B2C]/50" />
          <div className="absolute inset-0 bg-gradient-to-b from-[#160B2C]/55 via-[#160B2C]/25 to-[#160B2C]/65" />
        </div>
      </div>

      <div className="relative z-10 pt-24">
        <header className="px-6 pt-4 md:px-12 lg:px-24">
          <div className="mx-auto max-w-7xl">
            <div className="flex flex-wrap items-end justify-between gap-6">
              <div className="max-w-3xl">
                <span className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3.5 py-1 text-xs font-semibold uppercase tracking-[0.18em] text-brand-lime backdrop-blur-md">
                  <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
                  Freelancer Workspace · {user.workspaceName}
                </span>
                <h1
                  id="freelancer-workspace-heading"
                  className="mt-4 font-heading text-[clamp(2rem,4vw,3.1rem)] font-bold leading-[1.08] tracking-tight text-white drop-shadow-[0_4px_24px_rgba(22,11,44,0.55)]"
                >
                  Welcome back, {user.fullName}.
                </h1>
                <p className="mt-3 max-w-2xl text-sm leading-relaxed text-white/85 md:text-base">
                  Analyse client messages and uploaded briefs, resolve ambiguities with real evidence, and generate structured briefs saved to your workspace.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 rounded-full border border-white/20 bg-white/10 p-1.5 backdrop-blur-md">
                <button
                  type="button"
                  onClick={() => setTab("workspace")}
                  className={cn(
                    "inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-semibold transition",
                    tab === "workspace"
                      ? "bg-white text-brand-deep shadow-sm"
                      : "text-white/85 hover:bg-white/15 hover:text-white",
                  )}
                >
                  <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  Requirement Analysis
                </button>
                <button
                  type="button"
                  onClick={() => setTab("settings")}
                  className={cn(
                    "inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-semibold transition",
                    tab === "settings"
                      ? "bg-white text-brand-deep shadow-sm"
                      : "text-white/85 hover:bg-white/15 hover:text-white",
                  )}
                >
                  <Settings className="h-3.5 w-3.5" aria-hidden="true" />
                  Profile & Security
                </button>
              </div>
            </div>
            <EmailVerificationBanner variant="glass" />
          </div>
        </header>

        {tab === "workspace" ? (
          <WorkspaceContent showHeader={false} />
        ) : (
          <section
            aria-label="Profile and security settings"
            className="px-6 pb-24 pt-8 md:px-12 lg:px-24"
          >
            <div className="mx-auto max-w-7xl space-y-6">
              {notice && (
                <div
                  role={notice.tone === "error" ? "alert" : "status"}
                  className={cn(
                    "rounded-2xl border px-4 py-3 text-sm font-medium backdrop-blur-md",
                    notice.tone === "error"
                      ? "border-status-missing/40 bg-white/95 text-status-missing"
                      : "border-status-confirmed/40 bg-white/95 text-status-confirmed",
                  )}
                >
                  {notice.text}
                </div>
              )}

              <div className="grid gap-6 md:grid-cols-2">
                <section className="rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-8">
                  <h2 className="font-heading text-xl font-bold">Profile Settings</h2>
                  <p className="mt-1 text-xs text-brand-deep/65">{user.email}</p>
                  <form onSubmit={handleSaveProfile} className="mt-5 space-y-4">
                    <div>
                      <label
                        htmlFor="freelancer-full-name"
                        className="text-xs font-semibold uppercase tracking-wider text-brand-deep/65"
                      >
                        Full Name
                      </label>
                      <input
                        id="freelancer-full-name"
                        type="text"
                        required
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        className="mt-1.5 w-full rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor="freelancer-workspace-name"
                        className="text-xs font-semibold uppercase tracking-wider text-brand-deep/65"
                      >
                        Workspace Name
                      </label>
                      <input
                        id="freelancer-workspace-name"
                        type="text"
                        required
                        value={workspaceName}
                        onChange={(e) => setWorkspaceName(e.target.value)}
                        className="mt-1.5 w-full rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={busyAction}
                      className="rounded-full bg-brand-purple px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-deep disabled:opacity-60"
                    >
                      Save Profile
                    </button>
                  </form>
                </section>

                <section className="rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-8">
                  <h2 className="font-heading text-xl font-bold">Change Password</h2>
                  <p className="mt-1 text-xs text-brand-deep/65">
                    Keep your freelancer workspace account secure.
                  </p>
                  <form onSubmit={handleChangePassword} className="mt-5 space-y-4">
                    <input
                      type="password"
                      required
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                      placeholder="Current password"
                      aria-label="Current password"
                      className="w-full rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                    />
                    <input
                      type="password"
                      required
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="New password (min 8 chars)"
                      aria-label="New password"
                      className="w-full rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                    />
                    <input
                      type="password"
                      required
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Confirm new password"
                      aria-label="Confirm new password"
                      className="w-full rounded-xl border border-brand-deep/15 bg-brand-bg/50 px-4 py-3 text-sm outline-none focus:border-brand-purple"
                    />
                    <button
                      type="submit"
                      disabled={busyAction}
                      className="rounded-full bg-brand-deep px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-brand-purple disabled:opacity-60"
                    >
                      Update Password
                    </button>
                  </form>
                </section>
              </div>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
