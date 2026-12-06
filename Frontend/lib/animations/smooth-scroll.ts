"use client";

import { gsap } from "@/lib/animations/gsap";
import { prefersReducedMotion } from "@/lib/motion";

type SmoothScrollOptions = {
  /** Override duration in seconds. When omitted, scales smoothly with scroll distance (3-5s for long hero traversals). */
  duration?: number;
  /** Top offset in pixels to keep anchored targets clear of the fixed navbar. */
  offsetY?: number;
};

let activeScrollTween: gsap.core.Tween | null = null;
let detachUserCancel: (() => void) | null = null;

function cleanupScrollControl() {
  if (detachUserCancel) {
    detachUserCancel();
    detachUserCancel = null;
  }
  document.documentElement.style.scrollBehavior = "";
  activeScrollTween = null;
}

function cancelActiveScroll() {
  if (activeScrollTween) {
    activeScrollTween.kill();
  }
  cleanupScrollControl();
}

/**
 * Performs a controlled, ease-in-out GSAP ScrollToPlugin transition to an element ID.
 * Cancels cleanly on repeated clicks or manual user scroll input so wheel/touch scrolling
 * is never hijacked.
 */
export function smoothScrollToId(targetId: string, options: SmoothScrollOptions = {}): void {
  if (typeof window === "undefined") return;

  const target = document.getElementById(targetId);
  if (!target) return;

  const offsetY = options.offsetY ?? 88;
  cancelActiveScroll();

  const targetTop = Math.max(0, target.getBoundingClientRect().top + window.scrollY - offsetY);

  if (prefersReducedMotion()) {
    document.documentElement.style.scrollBehavior = "auto";
    window.scrollTo({ top: targetTop, behavior: "auto" });
    document.documentElement.style.scrollBehavior = "";
    return;
  }

  const distance = Math.abs(targetTop - window.scrollY);
  const viewportHeight = Math.max(1, window.innerHeight);
  const computedDuration =
    options.duration ??
    Math.min(5.2, Math.max(1.6, (distance / viewportHeight) * 0.6));

  // Temporarily bypass CSS `scroll-behavior: smooth` so it never fights ScrollToPlugin frames.
  document.documentElement.style.scrollBehavior = "auto";

  const onUserInput = () => {
    cancelActiveScroll();
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (
      event.key === "ArrowDown" ||
      event.key === "ArrowUp" ||
      event.key === "PageDown" ||
      event.key === "PageUp" ||
      event.key === "Home" ||
      event.key === "End" ||
      event.key === " "
    ) {
      cancelActiveScroll();
    }
  };

  window.addEventListener("wheel", onUserInput, { passive: true });
  window.addEventListener("touchstart", onUserInput, { passive: true });
  window.addEventListener("keydown", onKeyDown, { passive: true });

  detachUserCancel = () => {
    window.removeEventListener("wheel", onUserInput);
    window.removeEventListener("touchstart", onUserInput);
    window.removeEventListener("keydown", onKeyDown);
  };

  activeScrollTween = gsap.to(window, {
    scrollTo: { y: target, offsetY, autoKill: false },
    duration: computedDuration,
    ease: "sine.inOut",
    overwrite: "auto",
    onComplete: cleanupScrollControl,
    onInterrupt: cleanupScrollControl,
  });
}
