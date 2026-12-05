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

/**
 * Lightweight canvas of drifting petals and motes. Runs in a single
 * requestAnimationFrame loop with no React state updates. Disabled when the
 * user prefers reduced motion.
 */
export function AmbientCanvas({
  className,
  density = 0.00004,
  colours = ["#A78BFA", "#B6F34A", "#FDE68A"],
}: AmbientCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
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
    const dpr = Math.min(window.devicePixelRatio || 1, 2);

    const spawn = (anywhere = false): Particle => ({
      x: Math.random() * width,
      y: anywhere ? Math.random() * height : -12,
      r: 1.5 + Math.random() * 3,
      vx: 0.15 + Math.random() * 0.35,
      vy: 0.25 + Math.random() * 0.5,
      rot: Math.random() * Math.PI * 2,
      vr: (Math.random() - 0.5) * 0.02,
      colour: Math.floor(Math.random() * colours.length),
      alpha: 0.35 + Math.random() * 0.5,
    });

    const resize = () => {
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
        ctx.fillStyle = colours[p.colour];
        ctx.beginPath();
        ctx.ellipse(0, 0, p.r, p.r * 0.55, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
      frame = requestAnimationFrame(tick);
    };

    resize();
    frame = requestAnimationFrame(tick);
    window.addEventListener("resize", resize);

    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", resize);
    };
    // colours and density are treated as constants per mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reduced]);

  if (reduced) return null;

  return <canvas ref={canvasRef} aria-hidden="true" className={cn("block", className)} />;
}
