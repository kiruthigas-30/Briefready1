"use client";

import { useEffect, useRef } from "react";
import { useReducedMotion } from "@/hooks/use-reduced-motion";
import { cn } from "@/lib/utils";

type Particle = {
  x: number;
  y: number;
  r: number;
  vx: number;
  vy: number;
  rot: number;
  vr: number;
  colour: number;
  alpha: number;
};

type AmbientCanvasProps = {
  className?: string;
  /** Particles per square pixel. Capped at 60 particles in total. */
  density?: number;
  colours?: string[];
};

const DEFAULT_COLOURS = ["#A78BFA", "#B6F34A", "#FDE68A"];

/**
 * Lightweight canvas of drifting petals and motes. Runs in a single
 * requestAnimationFrame loop with no React state updates. Disabled when the
 * user prefers reduced motion, when scrolled off-screen, or when tab is hidden.
 */
export function AmbientCanvas({
  className,
  density = 0.00004,
  colours = DEFAULT_COLOURS,
}: AmbientCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const coloursRef = useRef<string[]>(colours);
  coloursRef.current = colours.length > 0 ? colours : DEFAULT_COLOURS;
  const reduced = useReducedMotion();

  useEffect(() => {
    if (reduced) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let width = 0;
    let height = 0;
    let particles: Particle[] = [];
    let frame = 0;
    let inViewport = true;
    let tabVisible = typeof document === "undefined" || document.visibilityState !== "hidden";

    const spawn = (anywhere = false): Particle => ({
      x: Math.random() * width,
      y: anywhere ? Math.random() * height : -12,
      r: 1.5 + Math.random() * 3,
      vx: 0.15 + Math.random() * 0.35,
      vy: 0.25 + Math.random() * 0.5,
      rot: Math.random() * Math.PI * 2,
      vr: (Math.random() - 0.5) * 0.02,
      colour: Math.floor(Math.random() * coloursRef.current.length),
      alpha: 0.35 + Math.random() * 0.5,
    });

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvas.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const count = Math.min(60, Math.floor(width * height * density));
      particles = Array.from({ length: count }, () => spawn(true));
    };

    const tick = () => {
      frame = 0;
      if (!inViewport || !tabVisible) return;
      const palette = coloursRef.current;
      ctx.clearRect(0, 0, width, height);
      for (const p of particles) {
        p.x += p.vx + Math.sin(p.y / 60) * 0.2;
        p.y += p.vy;
        p.rot += p.vr;
        if (p.y > height + 12) Object.assign(p, spawn());

        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(p.rot);
        ctx.globalAlpha = p.alpha;
        ctx.fillStyle = palette[p.colour % palette.length];
        ctx.beginPath();
        ctx.ellipse(0, 0, p.r, p.r * 0.55, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
      frame = requestAnimationFrame(tick);
    };

    const syncPlayback = () => {
      if (inViewport && tabVisible) {
        if (!frame) frame = requestAnimationFrame(tick);
      } else if (frame) {
        cancelAnimationFrame(frame);
        frame = 0;
      }
    };

    const observer =
      typeof IntersectionObserver !== "undefined"
        ? new IntersectionObserver(
            (entries) => {
              inViewport = entries.some((entry) => entry.isIntersecting);
              syncPlayback();
            },
            { threshold: 0 },
          )
        : null;
    observer?.observe(canvas);

    const onVisibilityChange = () => {
      tabVisible = document.visibilityState !== "hidden";
      syncPlayback();
    };
    document.addEventListener("visibilitychange", onVisibilityChange);

    resize();
    syncPlayback();
    window.addEventListener("resize", resize);

    return () => {
      if (frame) cancelAnimationFrame(frame);
      observer?.disconnect();
      document.removeEventListener("visibilitychange", onVisibilityChange);
      window.removeEventListener("resize", resize);
    };
  }, [reduced, density]);

  if (reduced) return null;

  return <canvas ref={canvasRef} aria-hidden="true" className={cn("block", className)} />;
}
