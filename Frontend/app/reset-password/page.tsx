"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowRight, CheckCircle2, Eye, EyeOff, KeyRound, Loader2 } from "lucide-react";
import { BriefReadyLogo } from "@/components/ui/logo";
import { ApiRequestError, resetPasswordWithToken } from "@/lib/api/auth";
import { resetPasswordSchema, type ResetPasswordValues } from "@/lib/auth-validation";

function ResetPasswordContent() {
  const searchParams = useSearchParams();
  const token = (searchParams.get("token") ?? "").trim();

  const [showPassword, setShowPassword] = useState(false);
  const [completed, setCompleted] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetPasswordValues>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { newPassword: "", confirmPassword: "" },
  });

  const onSubmit = async (values: ResetPasswordValues) => {
    if (isSubmitting) return;
    if (!token) {
      setNotice({
        tone: "error",
        text: "Reset token is missing from the link. Please request a new password reset email.",
      });
      return;
    }
    setNotice(null);
    try {
      const res = await resetPasswordWithToken({
        token,
        newPassword: values.newPassword,
        confirmPassword: values.confirmPassword,
      });
      setCompleted(true);
      setNotice({
        tone: "success",
        text: res.message || "Your password has been reset. Sign in with your new password.",
      });
    } catch (error) {
      setNotice({
        tone: "error",
        text:
          error instanceof ApiRequestError
            ? error.message
            : "Unable to reset password. The link may have expired.",
      });
    }
  };

  return (
    <main className="relative flex min-h-screen items-center justify-center bg-brand-bg px-4 pb-16 pt-28 md:px-8">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-80 bg-gradient-to-b from-brand-deep/10 to-transparent" />

      <div className="relative w-full max-w-md rounded-3xl border border-brand-deep/10 bg-white p-7 shadow-xl md:p-9">
        <div className="flex items-center justify-between">
          <BriefReadyLogo className="text-brand-deep" />
          <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-violet/15 px-3 py-1 text-xs font-semibold text-brand-purple">
            <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
            Password Reset
          </span>
        </div>

        <div className="mt-6">
          <h1 className="font-heading text-2xl font-bold tracking-tight text-brand-deep">
            Choose a new password
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-brand-deep/70">
            Enter a strong password of at least 8 characters to regain access to your BriefReady workspace.
          </p>
        </div>

        {!token && !completed ? (
          <div className="mt-6 space-y-4">
            <div role="alert" className="rounded-xl border border-status-missing/25 bg-status-missing/10 p-3.5 text-sm text-status-missing">
              Invalid password reset link: token parameter is missing.
            </div>
            <Link
              href="/forgot-password"
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-purple px-4 py-3 text-sm font-semibold text-white transition hover:bg-brand-deep"
            >
              Request a New Reset Link
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        ) : completed ? (
          <div className="mt-6 space-y-4">
            <div role="status" className="flex items-start gap-2.5 rounded-xl border border-status-confirmed/25 bg-status-confirmed/10 p-3.5 text-sm text-status-confirmed">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{notice?.text}</span>
            </div>
            <Link
              href="/freelancer/login"
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-purple px-4 py-3.5 text-sm font-semibold text-white transition hover:bg-brand-deep"
            >
              Sign In to BriefReady
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-6 space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="reset-new-password" className="text-sm font-medium text-brand-deep">
                New Password
              </label>
              <div className="relative">
                <input
                  id="reset-new-password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder="At least 8 characters"
                  aria-invalid={!!errors.newPassword}
                  className="w-full rounded-xl border border-brand-deep/15 bg-white px-4 py-3 pr-12 text-sm text-brand-deep outline-none focus:border-brand-purple focus:ring-4 focus:ring-brand-violet/25"
                  {...register("newPassword")}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-brand-deep/50 hover:text-brand-purple"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              {errors.newPassword?.message && (
                <p role="alert" className="flex items-center gap-1.5 text-xs text-status-missing">
                  <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                  {errors.newPassword.message}
                </p>
              )}
            </div>

            <div className="space-y-1.5">
              <label htmlFor="reset-confirm-password" className="text-sm font-medium text-brand-deep">
                Confirm New Password
              </label>
              <input
                id="reset-confirm-password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                placeholder="Repeat your new password"
                aria-invalid={!!errors.confirmPassword}
                className="w-full rounded-xl border border-brand-deep/15 bg-white px-4 py-3 text-sm text-brand-deep outline-none focus:border-brand-purple focus:ring-4 focus:ring-brand-violet/25"
                {...register("confirmPassword")}
              />
              {errors.confirmPassword?.message && (
                <p role="alert" className="flex items-center gap-1.5 text-xs text-status-missing">
                  <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                  {errors.confirmPassword.message}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-purple px-4 py-3.5 text-sm font-semibold text-white transition hover:bg-brand-deep disabled:opacity-60"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Resetting password…
                </>
              ) : (
                "Update Password"
              )}
            </button>

            {notice && (
              <div
                role="alert"
                className="rounded-xl border border-status-missing/25 bg-status-missing/10 p-3 text-sm text-status-missing"
              >
                <p>{notice.text}</p>
                <Link href="/forgot-password" className="mt-1.5 inline-block text-xs font-semibold underline">
                  Request another reset link
                </Link>
              </div>
            )}
          </form>
        )}

        <div className="mt-6 border-t border-brand-deep/10 pt-4 text-center text-xs text-brand-deep/70">
          <Link href="/freelancer/login" className="font-semibold text-brand-purple hover:underline">
            Back to Sign In
          </Link>
        </div>
      </div>
    </main>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-screen items-center justify-center bg-brand-bg pt-24">
          <Loader2 className="h-8 w-8 animate-spin text-brand-purple" />
        </main>
      }
    >
      <ResetPasswordContent />
    </Suspense>
  );
}
