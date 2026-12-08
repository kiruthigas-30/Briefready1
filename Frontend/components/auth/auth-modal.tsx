"use client";

import { forwardRef, useEffect, useRef, useState, type InputHTMLAttributes, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion, type Variants } from "motion/react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, Eye, EyeOff, Loader2, X } from "lucide-react";
import {
  ApiRequestError,
  loginUser,
  registerUser,
  requestPasswordReset,
  resendVerificationEmail,
} from "@/lib/api/auth";
import {
  ROLE_OPTIONS,
  getDashboardPathForRole,
  loginSchema,
  registerSchema,
  type LoginValues,
  type RegisterValues,
} from "@/lib/auth-validation";
import { BriefReadyLogo } from "@/components/ui/logo";
import { cn } from "@/lib/utils";
import { useAuthModal } from "./auth-modal-provider";

export type AuthMode = "login" | "register";

type NoticeTone = "info" | "success" | "error";
type NoticeState = { tone: NoticeTone; text: string } | null;

const container: Variants = {
  hidden: {},
  show: { transition: { staggerChildren: 0.06, delayChildren: 0.08 } },
};

const item: Variants = {
  hidden: { opacity: 0, y: 10 },
  show: { opacity: 1, y: 0, transition: { duration: 0.35, ease: "easeOut" } },
};

const inputClass =
  "w-full rounded-xl border border-brand-deep/15 bg-white px-4 py-3 text-sm text-brand-deep placeholder:text-brand-deep/40 outline-none transition focus:border-brand-purple focus:ring-4 focus:ring-brand-violet/25 aria-[invalid=true]:border-status-missing";

function getPasswordScore(password: string): number {
  if (password.length < 8) return 0;
  let score = 1;
  if (password.length >= 12) score += 1;
  if (/[a-z]/.test(password) && /[A-Z]/.test(password)) score += 1;
  if (/\d/.test(password) && /[^A-Za-z0-9]/.test(password)) score += 1;
  return score;
}

const STRENGTH_LABELS = ["Too short", "Weak", "Fair", "Good", "Strong"];
const STRENGTH_COLOURS = ["bg-status-missing", "bg-status-missing", "bg-status-unclear", "bg-status-unclear", "bg-status-confirmed"];

const PasswordInput = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function PasswordInput(props, ref) {
    const [visible, setVisible] = useState(false);
    return (
      <div className="relative">
        <input
          ref={ref}
          {...props}
          type={visible ? "text" : "password"}
          className={cn(inputClass, "pr-12")}
        />
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible}
          className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-brand-deep/50 transition hover:text-brand-purple"
        >
          {visible ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
    );
  },
);

function Field({ id, label, error, children }: { id: string; label: string; error?: string; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="text-sm font-medium text-brand-deep">
        {label}
      </label>
      {children}
      {error && (
        <p id={`${id}-error`} role="alert" className="flex items-center gap-1.5 text-xs text-status-missing">
          <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
          {error}
        </p>
      )}
    </div>
  );
}

function Notice({ notice }: { notice: NoticeState }) {
  if (!notice) return null;
  const toneClass =
    notice.tone === "error"
      ? "bg-status-missing/10 text-status-missing"
      : notice.tone === "success"
        ? "bg-status-confirmed/10 text-status-confirmed"
        : "bg-brand-violet/10 text-brand-deep";
  return (
    <div
      role={notice.tone === "error" ? "alert" : "status"}
      className={cn("rounded-xl p-3 text-sm leading-relaxed", toneClass)}
    >
      {notice.text}
    </div>
  );
}

function GooglePlaceholder({ onClick }: { onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex w-full items-center justify-center gap-3 rounded-xl border border-brand-deep/15 bg-white px-4 py-3 text-sm font-medium text-brand-deep transition hover:bg-brand-bg"
    >
      <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
        <path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.4h6.5c-.3 1.5-1.1 2.7-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.7z" />
        <path fill="#34A853" d="M12 24c3.2 0 6-1.1 7.9-2.9l-3.9-3c-1.1.7-2.5 1.2-4 1.2-3.1 0-5.7-2.1-6.6-4.9H1.4v3.1C3.3 21.3 7.4 24 12 24z" />
        <path fill="#FBBC05" d="M5.4 14.4c-.2-.7-.4-1.5-.4-2.4s.1-1.6.4-2.4V6.5H1.4C.5 8.2 0 10 0 12s.5 3.8 1.4 5.5l4-3.1z" />
        <path fill="#EA4335" d="M12 4.8c1.8 0 3.3.6 4.6 1.8l3.4-3.4C17.9 1.2 15.2 0 12 0 7.4 0 3.3 2.7 1.4 6.5l4 3.1C6.3 6.9 8.9 4.8 12 4.8z" />
      </svg>
      Continue with Google
      <span className="rounded-full bg-brand-bg px-2 py-0.5 text-[10px] uppercase tracking-wide text-brand-deep/60">Preview</span>
    </button>
  );
}

function LoginForm({
  onSwitch,
  prefillEmail,
  initialNotice,
}: {
  onSwitch: () => void;
  prefillEmail?: string;
  initialNotice?: NoticeState;
}) {
  const { setAuthenticatedUser, closeAuth } = useAuthModal();
  const router = useRouter();
  const [notice, setNotice] = useState<NoticeState>(initialNotice ?? null);
  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);
  const {
    register,
    handleSubmit,
    getValues,
    setError,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: prefillEmail ?? "", password: "", remember: false },
  });

  useEffect(() => {
    if (prefillEmail) {
      setValue("email", prefillEmail);
    }
  }, [prefillEmail, setValue]);

  useEffect(() => {
    if (initialNotice) {
      setNotice(initialNotice);
    }
  }, [initialNotice]);

  const onSubmit = async (values: LoginValues) => {
    if (isSubmitting) return;
    setNotice(null);
    try {
      const result = await loginUser(values);
      if (!mountedRef.current) return;
      setAuthenticatedUser(result.user);
      closeAuth();
      router.push(getDashboardPathForRole(result.user.role));
    } catch (error) {
      if (!mountedRef.current) return;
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

  return (
    <>
      <motion.div variants={item} initial="hidden" animate="show">
        <h2 id="auth-title" className="font-heading text-3xl font-bold tracking-tight">
          Welcome back.
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-brand-deep/70">
          Continue turning ideas into clear, actionable project plans.
        </p>
      </motion.div>

      <motion.form
        variants={container}
        initial="hidden"
        animate="show"
        onSubmit={handleSubmit(onSubmit)}
        noValidate
        className="mt-7 space-y-5"
      >
        <motion.div variants={item}>
          <Field id="login-email" label="Email address" error={errors.email?.message}>
            <input
              id="login-email"
              type="email"
              autoComplete="email"
              placeholder="you@studio.com"
              aria-invalid={!!errors.email}
              aria-describedby={errors.email ? "login-email-error" : undefined}
              className={inputClass}
              {...register("email")}
            />
          </Field>
        </motion.div>

        <motion.div variants={item}>
          <Field id="login-password" label="Password" error={errors.password?.message}>
            <PasswordInput
              id="login-password"
              autoComplete="current-password"
              placeholder="At least 8 characters"
              aria-invalid={!!errors.password}
              aria-describedby={errors.password ? "login-password-error" : undefined}
              {...register("password")}
            />
          </Field>
        </motion.div>

        <motion.div variants={item} className="flex items-center justify-between text-sm">
          <label className="inline-flex cursor-pointer items-center gap-2 text-brand-deep/80">
            <input type="checkbox" className="h-4 w-4 accent-brand-purple" {...register("remember")} />
            Remember me
          </label>
          <button
            type="button"
            onClick={async () => {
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
              } catch (err) {
                setNotice({
                  tone: "error",
                  text: err instanceof ApiRequestError ? err.message : "Unable to request password reset.",
                });
              }
            }}
            className="font-medium text-brand-purple underline-offset-4 hover:underline"
          >
            Forgot password?
          </button>
        </motion.div>

        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-brand-deep/65">
          <Link href="/forgot-password" onClick={closeAuth} className="font-medium text-brand-purple hover:underline">
            Open reset form
          </Link>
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
              } catch (err) {
                setNotice({
                  tone: "error",
                  text: err instanceof ApiRequestError ? err.message : "Unable to resend verification email.",
                });
              }
            }}
            className="font-medium text-brand-purple hover:underline"
          >
            Resend verification email
          </button>
        </div>

        <motion.div variants={item}>
          <button
            type="submit"
            disabled={isSubmitting}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-purple px-4 py-3.5 text-sm font-semibold text-white shadow-[0_10px_24px_-12px_rgba(109,40,217,0.8)] transition hover:bg-brand-deep disabled:cursor-wait disabled:opacity-80"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Signing in…
              </>
            ) : (
              "Sign In"
            )}
          </button>
        </motion.div>

        <motion.div variants={item} className="space-y-3">
          <Notice notice={notice} />
          <div className="flex items-center gap-3 text-xs uppercase tracking-wide text-brand-deep/40">
            <span className="h-px flex-1 bg-brand-deep/10" /> or <span className="h-px flex-1 bg-brand-deep/10" />
          </div>
          <GooglePlaceholder
            onClick={() =>
              setNotice({
                tone: "info",
                text: "Google sign-in is not enabled yet. Please sign in with your email and password.",
              })
            }
          />
        </motion.div>
      </motion.form>

      <p className="mt-7 text-center text-sm text-brand-deep/70">
        New to BriefReady?{" "}
        <button type="button" onClick={onSwitch} className="font-semibold text-brand-purple underline-offset-4 hover:underline">
          Create your account.
        </button>
      </p>
      <div className="mt-3 flex items-center justify-center gap-3 text-xs text-brand-deep/60">
        <Link href="/freelancer/login" onClick={closeAuth} className="font-medium text-brand-purple hover:underline">
          Freelancer Login
        </Link>
        <span aria-hidden="true">·</span>
        <Link href="/client/login" onClick={closeAuth} className="font-medium text-brand-purple hover:underline">
          Client Login
        </Link>
      </div>
    </>
  );
}

function RegisterForm({
  onSwitch,
  onRegistered,
}: {
  onSwitch: () => void;
  onRegistered: (email: string) => void;
}) {
  const { setAuthenticatedUser, closeAuth } = useAuthModal();
  const router = useRouter();
  const [notice, setNotice] = useState<NoticeState>(null);
  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);
  const {
    register,
    handleSubmit,
    setError,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      fullName: "",
      workEmail: "",
      password: "",
      confirmPassword: "",
      workspaceName: "",
      role: "",
      terms: false,
    },
  });

  const passwordScore = getPasswordScore(watch("password") ?? "");

  const onSubmit = async (values: RegisterValues) => {
    if (isSubmitting) return;
    setNotice(null);
    try {
      const result = await registerUser(values);
      if (!mountedRef.current) return;
      try {
        const loginRes = await loginUser({
          email: values.workEmail,
          password: values.password,
          remember: false,
          expectedRole: values.role as "Freelancer" | "Client",
        });
        if (!mountedRef.current) return;
        setAuthenticatedUser(loginRes.user);
        closeAuth();
        router.push(getDashboardPathForRole(loginRes.user.role));
      } catch {
        if (!mountedRef.current) return;
        onRegistered(result.user.email);
      }
    } catch (error) {
      if (!mountedRef.current) return;
      if (error instanceof ApiRequestError) {
        const fieldMap: Array<[keyof RegisterValues, string | undefined]> = [
          ["fullName", error.fieldErrors?.fullName?.[0] ?? error.fieldErrors?.full_name?.[0]],
          ["workEmail", error.fieldErrors?.workEmail?.[0] ?? error.fieldErrors?.email?.[0]],
          ["password", error.fieldErrors?.password?.[0]],
          ["confirmPassword", error.fieldErrors?.confirmPassword?.[0]],
          ["workspaceName", error.fieldErrors?.workspaceName?.[0] ?? error.fieldErrors?.workspace_name?.[0]],
          ["role", error.fieldErrors?.role?.[0]],
          ["terms", error.fieldErrors?.terms?.[0]],
        ];
        for (const [field, message] of fieldMap) {
          if (message) {
            setError(field, { message });
          }
        }
        setNotice({ tone: "error", text: error.message });
        return;
      }
      setNotice({ tone: "error", text: "Unable to create your account right now. Please try again." });
    }
  };

  return (
    <>
      <motion.div variants={item} initial="hidden" animate="show">
        <h2 id="auth-title" className="font-heading text-3xl font-bold tracking-tight">
          Let&apos;s build with clarity.
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-brand-deep/70">
          Create your workspace and bring every project requirement into focus.
        </p>
      </motion.div>

      <motion.form
        variants={container}
        initial="hidden"
        animate="show"
        onSubmit={handleSubmit(onSubmit)}
        noValidate
        className="mt-6 space-y-4"
      >
        <motion.div variants={item} className="grid gap-4 sm:grid-cols-2">
          <Field id="register-name" label="Full name" error={errors.fullName?.message}>
            <input
              id="register-name"
              autoComplete="name"
              aria-invalid={!!errors.fullName}
              aria-describedby={errors.fullName ? "register-name-error" : undefined}
              className={inputClass}
              {...register("fullName")}
            />
          </Field>
          <Field id="register-email" label="Work email" error={errors.workEmail?.message}>
            <input
              id="register-email"
              type="email"
              autoComplete="email"
              aria-invalid={!!errors.workEmail}
              aria-describedby={errors.workEmail ? "register-email-error" : undefined}
              className={inputClass}
              {...register("workEmail")}
            />
          </Field>
        </motion.div>

        <motion.div variants={item}>
          <Field id="register-password" label="Password" error={errors.password?.message}>
            <PasswordInput
              id="register-password"
              autoComplete="new-password"
              aria-invalid={!!errors.password}
              aria-describedby="register-strength"
              {...register("password")}
            />
          </Field>
          <div id="register-strength" className="mt-2 flex items-center gap-2" aria-live="polite">
            <div className="flex flex-1 gap-1" aria-hidden="true">
              {[0, 1, 2, 3].map((i) => (
                <span
                  key={i}
                  className={cn(
                    "h-1 flex-1 rounded-full bg-brand-deep/10 transition-colors duration-300",
                    i < passwordScore && STRENGTH_COLOURS[passwordScore],
                  )}
                />
              ))}
            </div>
            <span className="text-xs text-brand-deep/60">{STRENGTH_LABELS[passwordScore]}</span>
          </div>
        </motion.div>

        <motion.div variants={item} className="grid gap-4 sm:grid-cols-2">
          <Field id="register-confirm" label="Confirm password" error={errors.confirmPassword?.message}>
            <PasswordInput
              id="register-confirm"
              autoComplete="new-password"
              aria-invalid={!!errors.confirmPassword}
              aria-describedby={errors.confirmPassword ? "register-confirm-error" : undefined}
              {...register("confirmPassword")}
            />
          </Field>
          <Field id="register-workspace" label="Workspace name" error={errors.workspaceName?.message}>
            <input
              id="register-workspace"
              aria-invalid={!!errors.workspaceName}
              aria-describedby={errors.workspaceName ? "register-workspace-error" : undefined}
              className={inputClass}
              {...register("workspaceName")}
            />
          </Field>
        </motion.div>

        <motion.div variants={item}>
          <Field id="register-role" label="User type" error={errors.role?.message}>
            <select
              id="register-role"
              aria-invalid={!!errors.role}
              aria-describedby={errors.role ? "register-role-error" : undefined}
              className={inputClass}
              {...register("role")}
            >
              <option value="">Select user type</option>
              {ROLE_OPTIONS.map((role) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </select>
          </Field>
        </motion.div>

        <motion.div variants={item}>
          <label className="flex cursor-pointer items-start gap-3 text-sm leading-relaxed text-brand-deep/80">
            <input type="checkbox" className="mt-1 h-4 w-4 accent-brand-purple" aria-invalid={!!errors.terms} {...register("terms")} />
            <span>I agree to the Terms of Service and Privacy Policy.</span>
          </label>
          {errors.terms && (
            <p role="alert" className="mt-1.5 flex items-center gap-1.5 text-xs text-status-missing">
              <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
              {errors.terms.message}
            </p>
          )}
        </motion.div>

        <motion.div variants={item} className="space-y-3">
          <button
            type="submit"
            disabled={isSubmitting}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-purple px-4 py-3.5 text-sm font-semibold text-white shadow-[0_10px_24px_-12px_rgba(109,40,217,0.8)] transition hover:bg-brand-deep disabled:cursor-wait disabled:opacity-80"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Creating workspace…
              </>
            ) : (
              "Create My Account"
            )}
          </button>
          <Notice notice={notice} />
        </motion.div>
      </motion.form>

      <p className="mt-6 text-center text-sm text-brand-deep/70">
        Already have an account?{" "}
        <button type="button" onClick={onSwitch} className="font-semibold text-brand-purple underline-offset-4 hover:underline">
          Sign in.
        </button>
      </p>
    </>
  );
}

type AuthModalProps = {
  mode: AuthMode | null;
  onModeChange: (mode: AuthMode) => void;
  onClose: () => void;
};

export function AuthModal({ mode, onModeChange, onClose }: AuthModalProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLElement | null>(null);
  const [prefillEmail, setPrefillEmail] = useState<string | undefined>(undefined);
  const [loginNotice, setLoginNotice] = useState<NoticeState>(null);
  const isOpen = mode !== null;

  useEffect(() => {
    if (!isOpen) {
      setPrefillEmail(undefined);
      setLoginNotice(null);
      return;
    }

    triggerRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    return () => {
      document.body.style.overflow = previousOverflow;
      triggerRef.current?.focus?.();
      triggerRef.current = null;
    };
  }, [isOpen]);

  useEffect(() => {
    if (!mode) return;
    panelRef.current?.querySelector<HTMLInputElement>("input")?.focus();
  }, [mode]);

  useEffect(() => {
    if (!isOpen) return;

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
        return;
      }
      if (event.key !== "Tab" || !panelRef.current) return;

      const focusable = panelRef.current.querySelectorAll<HTMLElement>(
        'input:not([disabled]), button:not([disabled]), select, a[href], [tabindex]:not([tabindex="-1"])',
      );
      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];

      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [isOpen, onClose]);

  return (
    <AnimatePresence>
      {mode && (
        <motion.div
          key="auth-overlay"
          className="fixed inset-0 z-[60] flex items-center justify-center overflow-y-auto bg-brand-deep/60 p-4 backdrop-blur-md"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.25 }}
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) onClose();
          }}
        >
          <motion.div
            ref={panelRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="auth-title"
            initial={{ opacity: 0, y: 24, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.98 }}
            transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
            className="relative my-auto w-full max-w-md rounded-3xl bg-white p-7 shadow-2xl md:p-9"
          >
            <div className="mb-6 flex items-center justify-between">
              <BriefReadyLogo className="text-brand-deep" />
              <button
                type="button"
                onClick={onClose}
                aria-label="Close dialog"
                className="rounded-full p-2 text-brand-deep/60 transition hover:bg-brand-bg hover:text-brand-deep"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <motion.div
              key={mode}
              initial={{ opacity: 0, x: mode === "login" ? -14 : 14 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.35, ease: "easeOut" }}
            >
              {mode === "login" ? (
                <LoginForm
                  prefillEmail={prefillEmail}
                  initialNotice={loginNotice}
                  onSwitch={() => {
                    setLoginNotice(null);
                    onModeChange("register");
                  }}
                />
              ) : (
                <RegisterForm
                  onSwitch={() => {
                    setLoginNotice(null);
                    onModeChange("login");
                  }}
                  onRegistered={(email) => {
                    setPrefillEmail(email);
                    setLoginNotice({
                      tone: "success",
                      text: "Account created! Check your inbox for your welcome and email verification link before signing in.",
                    });
                    onModeChange("login");
                  }}
                />
              )}
            </motion.div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
