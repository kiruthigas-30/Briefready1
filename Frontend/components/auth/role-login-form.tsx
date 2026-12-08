"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowRight, Briefcase, Eye, EyeOff, Loader2, UserCheck } from "lucide-react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { BriefReadyLogo } from "@/components/ui/logo";
import {
  ApiRequestError,
  loginUser,
  requestPasswordReset,
  resendVerificationEmail,
} from "@/lib/api/auth";
import {
  getDashboardPathForRole,
  loginSchema,
  type LoginValues,
  type UserRole,
} from "@/lib/auth-validation";
import { cn } from "@/lib/utils";

type RoleLoginFormProps = {
  portalRole: UserRole;
};

export function RoleLoginForm({ portalRole }: RoleLoginFormProps) {
  const isFreelancer = portalRole === "Freelancer";
  const router = useRouter();
  const { user, isAuthLoading, setAuthenticatedUser, openAuth } = useAuthModal();
  const [showPassword, setShowPassword] = useState(false);
  const [notice, setNotice] = useState<{ tone: "info" | "success" | "error"; text: string } | null>(null);

  const {
    register,
    handleSubmit,
    getValues,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "", remember: false },
  });

  useEffect(() => {
    if (!isAuthLoading && user) {
      router.replace(getDashboardPathForRole(user.role));
    }
  }, [isAuthLoading, user, router]);

  const onSubmit = async (values: LoginValues) => {
    if (isSubmitting) return;
    setNotice(null);
    try {
      const result = await loginUser({
        ...values,
        expectedRole: portalRole,
      });
      setAuthenticatedUser(result.user);
      router.push(isFreelancer ? "/freelancer/dashboard" : "/client/dashboard");
    } catch (error) {
      if (error instanceof ApiRequestError) {
        if (error.fieldErrors?.email?.[0]) {
          setError("email", { message: error.fieldErrors.email[0] });
        }
        if (error.fieldErrors?.password?.[0]) {
          setError("password", { message: error.fieldErrors.password[0] });
        }
        setNotice({ tone: "error", text: error.message });
        return;
      }
      setNotice({ tone: "error", text: "Unable to sign in right now. Please try again." });
    }
  };

  const handleForgotPassword = async () => {
    const email = getValues("email")?.trim();
    if (!email) {
      setNotice({
        tone: "info",
        text: "Enter your email address above first, then click Forgot password.",
      });
      return;
    }
    try {
      const res = await requestPasswordReset(email);
      setNotice({ tone: "success", text: res.message });
    } catch (error) {
      setNotice({
        tone: "error",
        text: error instanceof ApiRequestError ? error.message : "Unable to request password reset.",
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
            {isFreelancer ? (
              <>
                <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
                Freelancer Portal
              </>
            ) : (
              <>
                <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Client Portal
              </>
            )}
          </span>
        </div>

        <div className="mt-6">
          <h1 className="font-heading text-3xl font-bold tracking-tight text-brand-deep">
            {isFreelancer ? "Freelancer Sign In" : "Client Sign In"}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-brand-deep/70">
            {isFreelancer
              ? "Access your Freelancer workspace, requirement analysis tools, and project briefs."
              : "Access your Client workspace to submit project requests and review structured briefs."}
          </p>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-7 space-y-5">
          <div className="space-y-1.5">
            <label htmlFor="role-login-email" className="text-sm font-medium text-brand-deep">
              {isFreelancer ? "Freelancer email address" : "Client email address"}
            </label>
            <input
              id="role-login-email"
              type="email"
              autoComplete="email"
              placeholder={isFreelancer ? "freelancer@studio.com" : "client@company.com"}
              aria-invalid={!!errors.email}
              className="w-full rounded-xl border border-brand-deep/15 bg-white px-4 py-3 text-sm text-brand-deep placeholder:text-brand-deep/40 outline-none transition focus:border-brand-purple focus:ring-4 focus:ring-brand-violet/25 aria-[invalid=true]:border-status-missing"
              {...register("email")}
            />
            {errors.email?.message && (
              <p role="alert" className="flex items-center gap-1.5 text-xs text-status-missing">
                <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                {errors.email.message}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <label htmlFor="role-login-password" className="text-sm font-medium text-brand-deep">
              Password
            </label>
            <div className="relative">
              <input
                id="role-login-password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                placeholder="At least 8 characters"
                aria-invalid={!!errors.password}
                className="w-full rounded-xl border border-brand-deep/15 bg-white px-4 py-3 pr-12 text-sm text-brand-deep placeholder:text-brand-deep/40 outline-none transition focus:border-brand-purple focus:ring-4 focus:ring-brand-violet/25 aria-[invalid=true]:border-status-missing"
                {...register("password")}
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-brand-deep/50 transition hover:text-brand-purple"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {errors.password?.message && (
              <p role="alert" className="flex items-center gap-1.5 text-xs text-status-missing">
                <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                {errors.password.message}
              </p>
            )}
          </div>

          <div className="flex items-center justify-between text-sm">
            <label className="inline-flex cursor-pointer items-center gap-2 text-brand-deep/80">
              <input type="checkbox" className="h-4 w-4 accent-brand-purple" {...register("remember")} />
              Remember me
            </label>
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={handleForgotPassword}
                className="font-medium text-brand-purple underline-offset-4 hover:underline"
              >
                Forgot password?
              </button>
              <Link
                href="/forgot-password"
                className="text-xs font-medium text-brand-deep/65 underline-offset-4 hover:text-brand-purple hover:underline"
              >
                Reset page
              </Link>
            </div>
          </div>

          <div className="flex justify-end text-xs">
            <button
              type="button"
              onClick={async () => {
                const email = getValues("email")?.trim();
                if (!email) {
                  setNotice({
                    tone: "info",
                    text: "Enter your email address above first, then click Resend verification.",
                  });
                  return;
                }
                try {
                  const res = await resendVerificationEmail(email);
                  setNotice({ tone: "success", text: res.message });
                } catch (error) {
                  setNotice({
                    tone: "error",
                    text: error instanceof ApiRequestError ? error.message : "Unable to resend verification email.",
                  });
                }
              }}
              className="font-medium text-brand-purple underline-offset-4 hover:underline"
            >
              Resend verification email
            </button>
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-purple px-4 py-3.5 text-sm font-semibold text-white shadow-[0_10px_24px_-12px_rgba(109,40,217,0.8)] transition hover:bg-brand-deep disabled:cursor-wait disabled:opacity-80"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Signing in…
              </>
            ) : (
              <>
                {isFreelancer ? "Sign In as Freelancer" : "Sign In as Client"}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </button>

          {notice && (
            <div
              role="status"
              className={cn(
                "rounded-xl p-3 text-sm leading-relaxed",
                notice.tone === "error" && "border border-status-missing/25 bg-status-missing/10 text-status-missing",
                notice.tone === "success" && "border border-status-confirmed/25 bg-status-confirmed/10 text-status-confirmed",
                notice.tone === "info" && "bg-brand-violet/10 text-brand-deep",
              )}
            >
              {notice.text}
            </div>
          )}
        </form>

        <div className="mt-7 space-y-3 border-t border-brand-deep/10 pt-5 text-center text-sm text-brand-deep/70">
          <p>
            {isFreelancer ? "Need a freelancer account?" : "Need a client account?"}{" "}
            <button
              type="button"
              onClick={() => openAuth("register")}
              className="font-semibold text-brand-purple underline-offset-4 hover:underline"
            >
              Create your account
            </button>
          </p>
          <p className="text-xs">
            {isFreelancer ? "Are you a client?" : "Are you a freelancer?"}{" "}
            <Link
              href={isFreelancer ? "/client/login" : "/freelancer/login"}
              className="font-semibold text-brand-deep underline-offset-4 hover:text-brand-purple hover:underline"
            >
              {isFreelancer ? "Switch to Client Login" : "Switch to Freelancer Login"}
            </Link>
          </p>
        </div>
      </div>
    </main>
  );
}
