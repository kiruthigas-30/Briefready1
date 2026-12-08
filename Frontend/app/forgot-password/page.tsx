"use client";

import { useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowLeft, Loader2, Mail } from "lucide-react";
import { BriefReadyLogo } from "@/components/ui/logo";
import { ApiRequestError, requestPasswordReset } from "@/lib/api/auth";
import { forgotPasswordSchema, type ForgotPasswordValues } from "@/lib/auth-validation";

export default function ForgotPasswordPage() {
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotPasswordValues>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: { email: "" },
  });

  const onSubmit = async (values: ForgotPasswordValues) => {
    if (isSubmitting) return;
    setNotice(null);
    try {
      const res = await requestPasswordReset(values.email);
      setNotice({
        tone: "success",
        text: res.message,
      });
    } catch (error) {
      setNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to request password reset right now.",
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
            <Mail className="h-3.5 w-3.5" aria-hidden="true" />
            Account Recovery
          </span>
        </div>

        <div className="mt-6">
          <h1 className="font-heading text-2xl font-bold tracking-tight text-brand-deep">
            Forgot your password?
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-brand-deep/70">
            Enter your registered email address and we will send a single-use password reset link if your account exists.
          </p>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-6 space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="forgot-email" className="text-sm font-medium text-brand-deep">
              Email address
            </label>
            <input
              id="forgot-email"
              type="email"
              autoComplete="email"
              placeholder="you@studio.com"
              aria-invalid={!!errors.email}
              className="w-full rounded-xl border border-brand-deep/15 bg-white px-4 py-3 text-sm text-brand-deep outline-none focus:border-brand-purple focus:ring-4 focus:ring-brand-violet/25"
              {...register("email")}
            />
            {errors.email?.message && (
              <p role="alert" className="flex items-center gap-1.5 text-xs text-status-missing">
                <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                {errors.email.message}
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
                Sending reset instructions…
              </>
            ) : (
              "Send Password Reset Link"
            )}
          </button>

          {notice && (
            <div
              role={notice.tone === "error" ? "alert" : "status"}
              className={`rounded-xl border p-3 text-sm leading-relaxed ${
                notice.tone === "error"
                  ? "border-status-missing/25 bg-status-missing/10 text-status-missing"
                  : "border-status-confirmed/25 bg-status-confirmed/10 text-status-confirmed"
              }`}
            >
              {notice.text}
            </div>
          )}
        </form>

        <div className="mt-6 border-t border-brand-deep/10 pt-4 text-center text-xs text-brand-deep/70">
          <Link
            href="/freelancer/login"
            className="inline-flex items-center gap-1.5 font-semibold text-brand-purple hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to Sign In
          </Link>
        </div>
      </div>
    </main>
  );
}
