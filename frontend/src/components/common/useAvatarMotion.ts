import { useEffect, useState, type RefObject } from "react";
import type { AvatarManifest } from "@/api/avatarAssets";

export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState<boolean>(() =>
    typeof window !== "undefined"
      ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
      : false
  );

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = (e: MediaQueryListEvent) => setReduced(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  return reduced;
}

export function useNaturalBlink(
  canBlink: boolean,
  manifest: AvatarManifest | null
): boolean {
  const [isBlinking, setIsBlinking] = useState(false);

  useEffect(() => {
    if (!canBlink) {
      setIsBlinking(false);
      return;
    }
    const cfg = manifest?.eyeTracking;
    const minMs = cfg?.blinkIntervalMs?.[0] ?? 3200;
    const maxMs = cfg?.blinkIntervalMs?.[1] ?? 6800;
    const durMs = cfg?.blinkDurationMs ?? 130;
    const timers: number[] = [];
    let cancelled = false;

    const add = (fn: () => void, ms: number) => {
      timers.push(window.setTimeout(fn, ms));
    };

    const scheduleNext = () => {
      if (cancelled) return;
      const delay = minMs + Math.random() * Math.max(400, maxMs - minMs);
      add(() => {
        if (cancelled) return;
        if (document.visibilityState !== "visible") {
          scheduleNext();
          return;
        }
        setIsBlinking(true);
        add(() => {
          if (cancelled) return;
          setIsBlinking(false);
          if (Math.random() < 0.15) {
            add(() => {
              if (cancelled) return;
              setIsBlinking(true);
              add(() => {
                if (cancelled) return;
                setIsBlinking(false);
                scheduleNext();
              }, Math.max(90, durMs - 15));
            }, 140);
          } else {
            scheduleNext();
          }
        }, durMs);
      }, delay);
    };

    scheduleNext();
    return () => {
      cancelled = true;
      for (const id of timers) window.clearTimeout(id);
      setIsBlinking(false);
    };
  }, [canBlink, manifest]);

  return isBlinking;
}

export function usePupilTracking(
  active: boolean,
  manifest: AvatarManifest | null,
  size: number,
  containerRef: RefObject<HTMLDivElement | null>,
  pupilsRef: RefObject<HTMLImageElement | null>
): void {
  useEffect(() => {
    const pupilsEl = pupilsRef.current;
    if (!active) {
      if (pupilsEl) pupilsEl.style.transform = "translate3d(0px, 0px, 0)";
      return;
    }

    const canvasSize = manifest?.canvasSize || 512;
    const maxShiftPx = manifest?.eyeTracking?.maxShiftPx ?? 9;
    const smoothing = manifest?.eyeTracking?.smoothing ?? 0.16;
    const smallGain = size < 64 ? 1.35 : 1.0;
    const maxPx = Math.min(maxShiftPx * (size / canvasSize) * smallGain, size * 0.048);

    let tx = 0;
    let ty = 0;
    let cx = 0;
    let cy = 0;
    let rafId: number | null = null;

    const step = () => {
      cx += (tx - cx) * smoothing;
      cy += (ty - cy) * smoothing;
      const done = Math.abs(tx - cx) < 0.03 && Math.abs(ty - cy) < 0.03;
      if (done) {
        cx = tx;
        cy = ty;
        rafId = null;
      } else {
        rafId = window.requestAnimationFrame(step);
      }
      if (pupilsRef.current) {
        pupilsRef.current.style.transform = `translate3d(${cx.toFixed(2)}px, ${cy.toFixed(2)}px, 0)`;
      }
    };

    const wake = () => {
      if (rafId === null) rafId = window.requestAnimationFrame(step);
    };

    const onPointerMove = (e: PointerEvent) => {
      const box = containerRef.current?.getBoundingClientRect();
      if (!box || box.width === 0) return;
      const dx = e.clientX - (box.left + box.width / 2);
      const dy = e.clientY - (box.top + box.height / 2);
      const radius = Math.max(160, Math.min(window.innerWidth, window.innerHeight) * 0.34);
      const dist = Math.hypot(dx, dy);
      const mag = dist > 0 ? Math.min(1, dist / radius) : 0;
      tx = dist > 0 ? (dx / dist) * mag * maxPx : 0;
      ty = dist > 0 ? (dy / dist) * mag * maxPx : 0;
      wake();
    };

    const onReset = () => {
      tx = 0;
      ty = 0;
      wake();
    };

    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("blur", onReset);
    document.addEventListener("mouseleave", onReset);
    return () => {
      if (rafId !== null) window.cancelAnimationFrame(rafId);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("blur", onReset);
      document.removeEventListener("mouseleave", onReset);
    };
  }, [active, manifest, size, containerRef, pupilsRef]);
}
