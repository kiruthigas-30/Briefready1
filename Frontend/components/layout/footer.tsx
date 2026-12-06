"use client";

import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { BriefReadyLogo } from "@/components/ui/logo";

export function Footer() {
  const { openAuth } = useAuthModal();
  const year = new Date().getFullYear();

  return (
    <footer className="border-t border-white/15 bg-brand-deep/65 px-6 py-16 text-white backdrop-blur-sm md:px-12 lg:px-24">
      <div className="mx-auto grid max-w-7xl gap-12 md:grid-cols-[1.4fr_1fr_1fr]">
        <div className="space-y-4">
          <BriefReadyLogo />
          <p className="max-w-sm text-sm leading-relaxed text-white/65">
            AI-powered requirement intelligence that turns vague client messages into clear, structured and actionable project briefs.
          </p>
        </div>

        <nav aria-label="Product">
          <h2 className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-violet">Product</h2>
          <ul className="mt-4 space-y-3 text-sm text-white/80">
            <li><a className="hover:text-brand-lime" href="#how-it-works">How It Works</a></li>
            <li><a className="hover:text-brand-lime" href="#features">Features</a></li>
            <li><a className="hover:text-brand-lime" href="#demo">Live Demo</a></li>
          </ul>
        </nav>

        <nav aria-label="Account">
          <h2 className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-violet">Account</h2>
          <ul className="mt-4 space-y-3 text-sm text-white/80">
            <li>
              <button type="button" onClick={() => openAuth("login")} className="hover:text-brand-lime">Login</button>
            </li>
            <li>
              <button type="button" onClick={() => openAuth("register")} className="hover:text-brand-lime">Register</button>
            </li>
            <li><a className="hover:text-brand-lime" href="#terms">Terms of Service</a></li>
            <li><a className="hover:text-brand-lime" href="#privacy">Privacy Policy</a></li>
          </ul>
        </nav>
      </div>

      <div className="mx-auto mt-14 flex max-w-7xl flex-col gap-2 border-t border-white/10 pt-6 text-xs text-white/50 md:flex-row md:justify-between">
        <p>&copy; {year} BriefReady. All rights reserved.</p>
        <p>Clarity before code. Confidence before commitment.</p>
      </div>
    </footer>
  );
}
