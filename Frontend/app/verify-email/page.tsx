"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AlertCircle, ArrowRight, CheckCircle2, Loader2, MailCheck } from "lucide-react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { BriefReadyLogo } from "@/components/ui/logo";
import {
  ApiRequestError,
  resendVerificationEmail,
  verifyEmailToken,
} from "@/lib/api/auth";
import { getDashboardPathForRole } from "@/lib/auth-validation";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const token = (searchParams.get("token") ?? "").trim();
  const { user, refreshAuth } = useAuthModal();
  const attemptedRef = useRef<string | null>(null);

  const [status, setStatus] = useState<"idle" | "verifying" | "verified" | "error">(
    token ? "verifying" : "idle",
  );
  const [message, setMessage] = useState<string>(
    token
      ? "Verifying your email address…"
      : "No verification token found in the link. Enter your email below to request a fresh verification link.",
  );

  const [resendEmail, setResendEmail] = useState<string>(user?.email ?? "");
  const [resending, setResending] = useState(false);
  const [resendNotice, setResendNotice] = useState<{
    tone: "success" | "error";
    text: string;
  } | null>(null);

  useEffect(() => {
    if (user?.email && !resendEmail) {
      setResendEmail(user.email);
    }
  }, [user, resendEmail]);

  useEffect(() => {
    if (!token || attemptedRef.current === token) return;
    attemptedRef.current = token;
    setStatus("verifying");
    setMessage("Verifying your email address…");

    void verifyEmailToken(token)
      .then(async (res) => {
        setStatus("verified");
        setMessage(res.message || "Email address verified successfully.");
        await refreshAuth();
      })
      .catch((error) => {
        setStatus("error");
        setMessage(
          error instanceof ApiRequestError
            ? error.message
            : "This verification link is invalid or has expired.",
        );
      });
  }, [token, refreshAuth]);

  const handleResend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (resending) return;
    const targetEmail = resendEmail.trim();
    if (!targetEmail && !user) {
      setResendNotice({ tone: "error", text: "Enter your account email address first." });
      return;
    }
    setResending(true);
    setResendNotice(null);
    try {
      const res = await resendVerificationEmail(targetEmail || undefined);
      setResendNotice({ tone: "success", text: res.message });
    } catch (error) {
      setResendNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to resend verification email.",
      });
    } finally {
      setResending(false);
    }
  };

  const dashboardHref = user ? getDashboardPathForRole(user.role) : "/freelancer/login";

  return (
    <main className="relative flex min-h-screen items-center justify-center bg-brand-bg px-4 pb-16 pt-28 md:px-8">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-80 bg-gradient-to-b from-brand-deep/10 to-transparent" />

      <div className="relative w-full max-w-md rounded-3xl border border-brand-deep/10 bg-white p-7 shadow-xl md:p-9">
        <div className="flex items-center justify-between">
          <BriefReadyLogo className="text-brand-deep" />
          <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-violet/15 px-3 py-1 text-xs font-semibold text-brand-purple">
            <MailCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Email Verification
          </span>
        </div>

        <div className="mt-6 space-y-4">
          <h1 className="font-heading text-2xl font-bold tracking-tight text-brand-deep">
            {status === "verified"
              ? "Email verified"
              : status === "verifying"
                ? "Verifying email…"
                : "Confirm your email address"}
          </h1>

          <div
            role={status === "error" ? "alert" : "status"}
            className={`flex items-start gap-3 rounded-2xl border p-4 text-sm leading-relaxed ${
              status === "verified"
                ? "border-status-confirmed/25 bg-status-confirmed/10 text-status-confirmed"
                : status === "error"
                  ? "border-status-missing/25 bg-status-missing/10 text-status-missing"
                  : "border-brand-deep/10 bg-brand-bg text-brand-deep/85"
            }`}
          >
            {status === "verifying" && <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin" />}
            {status === "verified" && <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />}
            {status === "error" && <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />}
            <span>{message}</span>
          </div>

          {status === "verified" ? (
            <Link
              href={dashboardHref}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-purple px-4 py-3.5 text-sm font-semibold text-white shadow-[0_10px_24px_-12px_rgba(109,40,217,0.8)] transition hover:bg-brand-deep"
            >
              {user ? "Go to Dashboard" : "Continue to Sign In"}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          ) : (
            <form onSubmit={handleResend} className="space-y-3 border-t border-brand-deep/10 pt-4">
              <p className="text-xs font-medium text-brand-deep/75">
                Need a new verification link?
              </p>
              <input
                type="email"
                value={resendEmail}
                onChange={(e) => setResendEmail(e.target.value)}
                placeholder="you@studio.com"
                aria-label="Account email for verification resend"
                className="w-full rounded-xl border border-brand-deep/15 bg-white px-4 py-3 text-sm text-brand-deep outline-none focus:border-brand-purple focus:ring-4 focus:ring-brand-violet/25"
              />
              <button
                type="submit"
                disabled={resending}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-purple px-4 py-3 text-sm font-semibold text-white transition hover:bg-brand-deep disabled:opacity-60"
              >
                {resending ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    Sending verification email…
                  </>
                ) : (
                  "Resend Verification Email"
                )}
              </button>

              {resendNotice && (
                <div
                  role={resendNotice.tone === "error" ? "alert" : "status"}
                  className={`rounded-xl p-3 text-xs leading-relaxed ${
                    resendNotice.tone === "error"
                      ? "bg-status-missing/10 text-status-missing"
                      : "bg-status-confirmed/10 text-status-confirmed"
                  }`}
                >
                  {resendNotice.text}
                </div>
              )}
            </form>
          )}
        </div>

        <div className="mt-6 border-t border-brand-deep/10 pt-4 text-center text-xs text-brand-deep/70">
          <Link href="/freelancer/login" className="font-semibold text-brand-purple hover:underline">
            Back to Sign In
          </Link>
        </div>
      </div>
    </main>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-screen items-center justify-center bg-brand-bg pt-24">
          <Loader2 className="h-8 w-8 animate-spin text-brand-purple" />
        </main>
      }
    >
      <VerifyEmailContent />
    </Suspense>
  );
}
