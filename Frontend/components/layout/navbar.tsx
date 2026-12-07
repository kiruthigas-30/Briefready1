"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { Menu, X } from "lucide-react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { BriefReadyLogo } from "@/components/ui/logo";
import { useActiveSection } from "@/hooks/use-active-section";
import { getDashboardPathForRole, isClientRole } from "@/lib/auth-validation";
import { NAV_ITEMS, NAV_SECTION_IDS } from "@/lib/nav";
import { cn } from "@/lib/utils";

export function Navbar() {
  const [scrolled, setScrolled] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const active = useActiveSection(NAV_SECTION_IDS);
  const pathname = usePathname();
  const isSubPage = pathname !== "/";
  const { openAuth, user, isLoggingOut, logout } = useAuthModal();
  const dashboardHref = user ? getDashboardPathForRole(user.role) : "/freelancer/dashboard";
  const dashboardLabel = user && isClientRole(user.role) ? "Client Dashboard" : "Freelancer Dashboard";

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 48);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const openFromMenu = (mode: "login" | "register") => {
    setMenuOpen(false);
    openAuth(mode);
  };

  return (
    <header className="fixed inset-x-0 top-0 z-50 px-4 py-3 md:px-8">
      <nav
        aria-label="Primary"
        className={cn(
          "mx-auto flex max-w-7xl items-center justify-between gap-6 rounded-full px-4 py-2.5 transition-all duration-500 lg:px-6",
          scrolled || isSubPage
            ? "border border-brand-deep/10 bg-white/85 text-brand-deep shadow-lg backdrop-blur-xl"
            : "border border-transparent text-white",
        )}
      >
        <Link href="/#home" className="flex items-center" aria-label="BriefReady home">
          <BriefReadyLogo />
        </Link>

        <ul className="hidden items-center gap-1 md:flex">
          {NAV_ITEMS.map((item) => {
            const isActive = !isSubPage && active === item.id;
            return (
              <li key={item.id}>
                <Link
                  href={isSubPage ? `/${item.href}` : item.href}
                  aria-current={isActive ? "location" : undefined}
                  className={cn(
                    "relative block rounded-full px-4 py-2 text-sm font-medium transition",
                    isActive
                      ? scrolled || isSubPage
                        ? "text-brand-purple"
                        : "text-white"
                      : "opacity-70 hover:opacity-100",
                  )}
                >
                  {item.label}
                  {isActive && (
                    <motion.span
                      layoutId="nav-indicator"
                      className="absolute inset-x-4 -bottom-0.5 h-0.5 rounded-full bg-brand-lime"
                      transition={{ type: "spring", stiffness: 380, damping: 32 }}
                    />
                  )}
                </Link>
              </li>
            );
          })}
        </ul>

        <div className="hidden items-center gap-2 md:flex">
          {user ? (
            <>
              <Link
                href={dashboardHref}
                className="rounded-full bg-brand-lime px-4 py-2 text-sm font-semibold text-brand-deep shadow-[0_0_20px_-6px_rgba(182,243,74,0.7)] transition hover:-translate-y-0.5"
              >
                {dashboardLabel}
              </Link>
              <span className="max-w-[140px] truncate px-2 py-2 text-sm font-medium opacity-85" title={user.email}>
                {user.fullName}
              </span>
              <button
                type="button"
                disabled={isLoggingOut}
                onClick={() => void logout()}
                className={cn(
                  "rounded-full px-4 py-2 text-sm font-semibold transition disabled:opacity-60",
                  scrolled || isSubPage
                    ? "border border-brand-deep/15 text-brand-deep hover:bg-brand-bg"
                    : "border border-white/25 text-white hover:bg-white/10",
                )}
              >
                {isLoggingOut ? "Signing out…" : "Logout"}
              </button>
            </>
          ) : (
            <>
              <Link
                href="/freelancer/login"
                className="rounded-full px-3.5 py-2 text-sm font-medium opacity-80 transition hover:opacity-100"
              >
                Freelancer Login
              </Link>
              <Link
                href="/client/login"
                className="rounded-full px-3.5 py-2 text-sm font-medium opacity-80 transition hover:opacity-100"
              >
                Client Login
              </Link>
              <button
                type="button"
                onClick={() => openAuth("register")}
                className="rounded-full bg-brand-lime px-5 py-2 text-sm font-semibold text-brand-deep shadow-[0_0_20px_-6px_rgba(182,243,74,0.7)] transition hover:-translate-y-0.5"
              >
                Get Started
              </button>
            </>
          )}
        </div>

        <button
          type="button"
          onClick={() => setMenuOpen((open) => !open)}
          aria-expanded={menuOpen}
          aria-controls="mobile-menu"
          aria-label={menuOpen ? "Close menu" : "Open menu"}
          className="relative flex h-10 w-10 items-center justify-center rounded-full md:hidden"
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </nav>

      <AnimatePresence>
        {menuOpen && (
          <motion.div
            id="mobile-menu"
            key="mobile-menu"
            initial={{ opacity: 0, y: -12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.3 }}
            className="fixed inset-0 z-40 flex flex-col justify-center bg-brand-deep/97 px-8 pt-24 text-white md:hidden"
          >
            <ul className="space-y-2">
              {NAV_ITEMS.map((item, index) => (
                <motion.li
                  key={item.id}
                  initial={{ opacity: 0, x: -16 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.08 + index * 0.06 }}
                >
                  <a
                    href={item.href}
                    onClick={() => setMenuOpen(false)}
                    className="block py-3 font-heading text-3xl font-semibold"
                  >
                    {item.label}
                  </a>
                </motion.li>
              ))}
            </ul>
            <div className="mt-10 flex flex-col gap-3">
              {user ? (
                <div className="flex gap-3">
                  <Link
                    href={dashboardHref}
                    onClick={() => setMenuOpen(false)}
                    className="flex-1 rounded-full bg-brand-lime px-5 py-3 text-center text-sm font-semibold text-brand-deep"
                  >
                    {dashboardLabel}
                  </Link>
                  <button
                    type="button"
                    disabled={isLoggingOut}
                    onClick={() => {
                      setMenuOpen(false);
                      void logout();
                    }}
                    className="flex-1 rounded-full border border-white/25 px-5 py-3 text-sm font-semibold disabled:opacity-60"
                  >
                    {isLoggingOut ? "Signing out…" : "Logout"}
                  </button>
                </div>
              ) : (
                <>
                  <div className="flex gap-3">
                    <Link
                      href="/freelancer/login"
                      onClick={() => setMenuOpen(false)}
                      className="flex-1 rounded-full border border-white/25 px-4 py-3 text-center text-sm font-semibold"
                    >
                      Freelancer Login
                    </Link>
                    <Link
                      href="/client/login"
                      onClick={() => setMenuOpen(false)}
                      className="flex-1 rounded-full border border-white/25 px-4 py-3 text-center text-sm font-semibold"
                    >
                      Client Login
                    </Link>
                  </div>
                  <button
                    type="button"
                    onClick={() => openFromMenu("register")}
                    className="w-full rounded-full bg-brand-lime px-5 py-3 text-sm font-semibold text-brand-deep"
                  >
                    Get Started
                  </button>
                </>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </header>
  );
}
