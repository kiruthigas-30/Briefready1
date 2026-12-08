"use client";

import { useEffect, useRef, type RefObject } from "react";
import { ScrollTrigger } from "@/lib/animations/gsap";
import {
  HERO_FRAME_COUNT,
  HERO_FRAME_URLS,
  HERO_MAX_FRAME_INDEX,
} from "@/lib/hero-frames";
import { cn } from "@/lib/utils";

type FrameStatus = "idle" | "loading" | "loaded" | "error";

type HeroSequenceCanvasProps = {
  /** Scroll container section driving the animation progress (0..1). */
  containerRef: RefObject<HTMLElement | null>;
  /** When true, skips scroll animation and renders a single static frame. */
  reducedMotion: boolean;
  className?: string;
};

const PRIORITY_INITIAL_FRAMES = 6;
const CONCURRENT_LOAD_LIMIT = 4;
const BASE_SMOOTHING = 0.16;

/**
 * Full-viewport HTML5 Canvas rendering a scroll-linked cinematic frame
 * sequence using progressive preloading, requestAnimationFrame interpolation,
 * and Retina-aware cover-fit drawing outside React's render cycle.
 */
export function HeroSequenceCanvas({
  containerRef,
  reducedMotion,
  className,
}: HeroSequenceCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const currentFrameRef = useRef<number>(0);
  const targetFrameRef = useRef<number>(0);
  const scrollProgressRef = useRef<number>(0);
  const loadedFramesRef = useRef<(HTMLImageElement | null)[]>(
    Array.from({ length: HERO_FRAME_COUNT }, () => null),
  );
  const frameStatusRef = useRef<FrameStatus[]>(
    Array.from({ length: HERO_FRAME_COUNT }, () => "idle"),
  );
  const animationFrameIdRef = useRef<number | null>(null);
  const lastDrawnFrameRef = useRef<number>(-1);
  const needsRedrawRef = useRef<boolean>(false);

  useEffect(() => {
    const canvas = canvasRef.current;
    const triggerEl = containerRef.current;
    if (!canvas || !triggerEl) return;

    const ctx = canvas.getContext("2d", { alpha: false });
    if (!ctx) return;

    let disposed = false;
    let cssWidth = 0;
    let cssHeight = 0;
    let currentDpr = 1;
    let lastTimestamp = 0;
    let activeLoads = 0;
    let nextBatchCursor = 0;
    const activeImages = new Set<HTMLImageElement>();

    const syncCanvasSize = (): boolean => {
      const rect = canvas.getBoundingClientRect();
      const nextWidth = Math.round(rect.width);
      const nextHeight = Math.round(rect.height);
      const nextDpr = Math.min(window.devicePixelRatio || 1, 2);

      if (nextWidth <= 0 || nextHeight <= 0) return false;

      const targetBackingWidth = Math.round(nextWidth * nextDpr);
      const targetBackingHeight = Math.round(nextHeight * nextDpr);

      if (
        nextWidth !== cssWidth ||
        nextHeight !== cssHeight ||
        nextDpr !== currentDpr ||
        canvas.width !== targetBackingWidth ||
        canvas.height !== targetBackingHeight
      ) {
        cssWidth = nextWidth;
        cssHeight = nextHeight;
        currentDpr = nextDpr;
        canvas.width = targetBackingWidth;
        canvas.height = targetBackingHeight;
        ctx.setTransform(currentDpr, 0, 0, currentDpr, 0, 0);
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = "high";
        needsRedrawRef.current = true;
        return true;
      }
      return false;
    };

    const findNearestLoadedFrame = (desiredIndex: number): number | null => {
      const frames = loadedFramesRef.current;
      if (frames[desiredIndex]) return desiredIndex;

      for (let offset = 1; offset <= HERO_MAX_FRAME_INDEX; offset++) {
        const before = desiredIndex - offset;
        if (before >= 0 && frames[before]) return before;
        const after = desiredIndex + offset;
        if (after <= HERO_MAX_FRAME_INDEX && frames[after]) return after;
      }
      return null;
    };

    const drawFrame = (frameIndex: number): boolean => {
      if (cssWidth <= 0 || cssHeight <= 0) {
        syncCanvasSize();
      }
      if (cssWidth <= 0 || cssHeight <= 0) return false;

      const img = loadedFramesRef.current[frameIndex];
      if (!img || !img.complete || img.naturalWidth === 0) return false;

      const imgRatio = img.naturalWidth / img.naturalHeight;
      const viewRatio = cssWidth / cssHeight;

      let drawWidth: number;
      let drawHeight: number;
      let offsetX: number;
      let offsetY: number;

      if (viewRatio > imgRatio) {
        drawWidth = cssWidth;
        drawHeight = cssWidth / imgRatio;
        offsetX = 0;
        offsetY = (cssHeight - drawHeight) * 0.5;
      } else {
        drawHeight = cssHeight;
        drawWidth = cssHeight * imgRatio;
        offsetX = (cssWidth - drawWidth) * 0.5;
        offsetY = 0;
      }

      ctx.drawImage(img, offsetX, offsetY, drawWidth, drawHeight);
      canvas.dataset.frameIndex = String(frameIndex);
      canvas.dataset.targetFrame = String(targetFrameRef.current);
      canvas.dataset.scrollProgress = scrollProgressRef.current.toFixed(4);
      return true;
    };

    const stopLoop = () => {
      if (animationFrameIdRef.current !== null) {
        cancelAnimationFrame(animationFrameIdRef.current);
        animationFrameIdRef.current = null;
      }
      lastTimestamp = 0;
    };

    const tick = (timestamp: number) => {
      if (disposed) {
        stopLoop();
        return;
      }

      const dt = lastTimestamp === 0 ? 16.667 : Math.min(64, Math.max(1, timestamp - lastTimestamp));
      lastTimestamp = timestamp;

      if (reducedMotion) {
        const readyFrame = findNearestLoadedFrame(0);
        if (readyFrame !== null && (readyFrame !== lastDrawnFrameRef.current || needsRedrawRef.current)) {
          if (drawFrame(readyFrame)) {
            lastDrawnFrameRef.current = readyFrame;
            needsRedrawRef.current = false;
          }
        }
        animationFrameIdRef.current = null;
        lastTimestamp = 0;
        return;
      }

      const target = targetFrameRef.current;
      const diff = target - currentFrameRef.current;

      if (Math.abs(diff) < 0.015) {
        currentFrameRef.current = target;
      } else {
        const smoothingFactor = 1 - Math.pow(1 - BASE_SMOOTHING, dt / 16.667);
        currentFrameRef.current += diff * Math.min(0.45, Math.max(0.05, smoothingFactor));
      }

      const desiredIndex = Math.min(
        HERO_MAX_FRAME_INDEX,
        Math.max(0, Math.round(currentFrameRef.current)),
      );
      const resolvedIndex = findNearestLoadedFrame(desiredIndex);

      if (
        resolvedIndex !== null &&
        (resolvedIndex !== lastDrawnFrameRef.current || needsRedrawRef.current)
      ) {
        if (drawFrame(resolvedIndex)) {
          lastDrawnFrameRef.current = resolvedIndex;
          needsRedrawRef.current = false;
        }
      }

      const settled =
        Math.abs(target - currentFrameRef.current) < 0.015 &&
        !needsRedrawRef.current &&
        (resolvedIndex === desiredIndex || frameStatusRef.current[desiredIndex] === "error");

      if (settled) {
        animationFrameIdRef.current = null;
        lastTimestamp = 0;
      } else {
        animationFrameIdRef.current = requestAnimationFrame(tick);
      }
    };

    const startLoop = () => {
      if (disposed || animationFrameIdRef.current !== null) return;
      animationFrameIdRef.current = requestAnimationFrame(tick);
    };

    const pumpBatchQueue = () => {
      if (disposed || reducedMotion) return;

      while (activeLoads < CONCURRENT_LOAD_LIMIT && nextBatchCursor < HERO_FRAME_COUNT) {
        const index = nextBatchCursor++;
        if (frameStatusRef.current[index] === "idle") {
          loadFrame(index);
        }
      }
    };

    const loadFrame = (index: number) => {
      if (disposed) return;
      if (index < 0 || index >= HERO_FRAME_COUNT) return;
      if (frameStatusRef.current[index] !== "idle") return;

      frameStatusRef.current[index] = "loading";
      activeLoads += 1;

      const img = new Image();
      img.decoding = "async";
      activeImages.add(img);

      const finalize = () => {
        activeImages.delete(img);
        img.onload = null;
        img.onerror = null;
        activeLoads = Math.max(0, activeLoads - 1);
      };

      img.onload = () => {
        finalize();
        if (disposed) return;

        if (img.naturalWidth > 0) {
          loadedFramesRef.current[index] = img;
          frameStatusRef.current[index] = "loaded";
          needsRedrawRef.current = true;
          startLoop();
        } else {
          frameStatusRef.current[index] = "error";
        }

        if (index === 0 && !reducedMotion) {
          // Prioritize the opening frames immediately once frame 0 arrives,
          // then progressively stream the remaining sequence in batches.
          const openingEnd = Math.min(HERO_FRAME_COUNT, PRIORITY_INITIAL_FRAMES);
          for (let i = 1; i < openingEnd; i++) {
            loadFrame(i);
          }
          nextBatchCursor = Math.max(nextBatchCursor, openingEnd);
        }
        pumpBatchQueue();
      };

      img.onerror = () => {
        finalize();
        if (disposed) return;
        frameStatusRef.current[index] = "error";
        if (index === 0 && !reducedMotion) {
          nextBatchCursor = Math.max(nextBatchCursor, 1);
        }
        pumpBatchQueue();
      };

      img.src = HERO_FRAME_URLS[index];
    };

    // Initialize dimensions and start loading frame 0 immediately.
    syncCanvasSize();
    loadFrame(0);

    // If frame 0 was already cached across a hot-rebind, draw right away.
    if (loadedFramesRef.current[0]) {
      needsRedrawRef.current = true;
      startLoop();
    }

    if (!reducedMotion) {
      // Kick off the initial priority window alongside frame 0 so early scroll is instant.
      const openingEnd = Math.min(HERO_FRAME_COUNT, PRIORITY_INITIAL_FRAMES);
      for (let i = 1; i < openingEnd; i++) {
        loadFrame(i);
      }
      nextBatchCursor = openingEnd;
      pumpBatchQueue();
    }

    let scrollTriggerInstance: ScrollTrigger | null = null;
    if (!reducedMotion) {
      scrollTriggerInstance = ScrollTrigger.create({
        trigger: triggerEl,
        start: "top top",
        end: "bottom bottom",
        onUpdate: (self) => {
          const progress = Math.min(1, Math.max(0, self.progress));
          scrollProgressRef.current = progress;
          const nextTarget = Math.min(
            HERO_MAX_FRAME_INDEX,
            Math.max(0, Math.round(progress * HERO_MAX_FRAME_INDEX)),
          );
          targetFrameRef.current = nextTarget;

          // Prioritize fast-scroll target frame immediately if not yet loaded.
          if (frameStatusRef.current[nextTarget] === "idle") {
            loadFrame(nextTarget);
          }
          startLoop();
        },
      });

      const initialProgress = Math.min(1, Math.max(0, scrollTriggerInstance.progress));
      scrollProgressRef.current = initialProgress;
      const initialTarget = Math.min(
        HERO_MAX_FRAME_INDEX,
        Math.max(0, Math.round(initialProgress * HERO_MAX_FRAME_INDEX)),
      );
      targetFrameRef.current = initialTarget;
      currentFrameRef.current = initialTarget;
      if (frameStatusRef.current[initialTarget] === "idle") {
        loadFrame(initialTarget);
      }
      startLoop();
    }

    const handleResize = () => {
      if (syncCanvasSize()) {
        startLoop();
      }
    };

    const resizeObserver = new ResizeObserver(handleResize);
    resizeObserver.observe(canvas);
    window.addEventListener("resize", handleResize, { passive: true });

    return () => {
      disposed = true;
      stopLoop();
      scrollTriggerInstance?.kill();
      resizeObserver.disconnect();
      window.removeEventListener("resize", handleResize);
      activeImages.forEach((img) => {
        img.onload = null;
        img.onerror = null;
        img.src = "";
      });
      activeImages.clear();
    };
  }, [containerRef, reducedMotion]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={cn("pointer-events-none sticky top-0 z-0 block h-screen w-full", className)}
    />
  );
}
