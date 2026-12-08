"use client";

import { useState } from "react";
import { CheckCircle2, Loader2, MailWarning, Send } from "lucide-react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { ApiRequestError, resendVerificationEmail } from "@/lib/api/auth";
import { cn } from "@/lib/utils";

export function EmailVerificationBanner({ variant = "light" }: { variant?: "light" | "glass" }) {
  const { user, refreshAuth } = useAuthModal();
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  if (!user) return null;

  if (user.emailVerified) {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold",
          variant === "glass"
            ? "border border-status-confirmed/35 bg-white/15 text-brand-lime backdrop-blur-md"
            : "bg-status-confirmed/10 text-status-confirmed",
        )}
      >
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        Email verified
      </span>
    );
  }

  const handleResend = async () => {
    if (sending) return;
    setSending(true);
    setNotice(null);
    try {
      const res = await resendVerificationEmail(user.email);
      setNotice({
        tone: "success",
        text: res.message || "Verification email sent. Check your inbox.",
      });
    } catch (error) {
      setNotice({
        tone: "error",
        text:
          error instanceof ApiRequestError
            ? error.message
            : "Unable to resend verification email right now.",
      });
    } finally {
      setSending(false);
    }
  };

  return (
    <div
      className={cn(
        "mt-4 rounded-2xl border p-4 text-sm",
        variant === "glass"
          ? "border-status-unclear/40 bg-white/90 text-brand-deep shadow-[0_18px_40px_-24px_rgba(22,11,44,0.5)] backdrop-blur-md"
          : "border-status-unclear/35 bg-status-unclear/10 text-brand-deep",
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <MailWarning className="mt-0.5 h-4 w-4 shrink-0 text-[#A16207]" aria-hidden="true" />
          <div>
            <p className="font-semibold text-brand-deep">Verify your email address</p>
            <p className="mt-0.5 text-xs text-brand-deep/75">
              Your account ({user.email}) is not verified yet. Open the link we sent to your inbox or request a fresh one.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={sending}
            onClick={() => void handleResend()}
            className="inline-flex items-center gap-1.5 rounded-full bg-brand-purple px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-deep disabled:opacity-60"
          >
            {sending ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                Sending…
              </>
            ) : (
              <>
                <Send className="h-3.5 w-3.5" aria-hidden="true" />
                Resend Verification Email
              </>
            )}
          </button>
          <button
            type="button"
            onClick={() => void refreshAuth()}
            className="rounded-full border border-brand-deep/15 px-3 py-2 text-xs font-semibold text-brand-deep/75 transition hover:border-brand-purple"
          >
            I&apos;ve Verified
          </button>
        </div>
      </div>

      {notice && (
        <p
          role={notice.tone === "error" ? "alert" : "status"}
          className={cn(
            "mt-2.5 text-xs font-medium",
            notice.tone === "error" ? "text-status-missing" : "text-status-confirmed",
          )}
        >
          {notice.text}
        </p>
      )}
    </div>
  );
}
