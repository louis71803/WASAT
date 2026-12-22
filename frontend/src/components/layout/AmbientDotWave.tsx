import React, { useEffect, useRef } from "react";
import { useAppStore } from "@/stores/useAppStore";

interface TrailRipple { x: number; y: number; age: number; strength: number }
interface ClickRipple { x: number; y: number; startTime: number; maxRadius: number; speed: number }
interface Palette {
  baseRgb: [number, number, number];
  baseAlpha: number;
  glowRgb: [number, number, number];
  glowAlpha: number;
}

const LIGHT_PALETTE: Palette = {
  baseRgb: [148, 134, 118], baseAlpha: 0.28, glowRgb: [217, 119, 87], glowAlpha: 0.85,
};
const DARK_PALETTE: Palette = {
  baseRgb: [176, 162, 146], baseAlpha: 0.22, glowRgb: [230, 169, 114], glowAlpha: 0.84,
};

const SPACING = 30;
const BASE_R = 1.35;
const MAX_R = 4.1;
const POINTER_R = 152;
const TRAIL_LIFE = 0.85;
const TRAIL_SPEED = 148;
const TRAIL_BAND = 54;
const CLICK_MAX_R = 280;
const CLICK_SPEED = 320;
const CLICK_BAND = 48;
const CLICK_BOOST_R = 2.6;

export const AmbientDotWave: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const darkMode = useAppStore((s) => s.darkMode);
  const paletteRef = useRef<Palette>(darkMode ? DARK_PALETTE : LIGHT_PALETTE);
  const wakeRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    paletteRef.current = darkMode ? DARK_PALETTE : LIGHT_PALETTE;
    wakeRef.current?.();
  }, [darkMode]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let width = 0, height = 0, cols = 0, rows = 0, ox = 0, oy = 0;
    let grid = new Float32Array(0);
    const pointer = { x: -9999, y: -9999, active: false };
    const lastTrail = { x: -9999, y: -9999 };
    const trails: TrailRipple[] = [];
    const clicks: ClickRipple[] = [];
    let rafId: number | null = null;
    let lastTs = 0;

    const rebuild = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      cols = Math.ceil(width / SPACING) + 1;
      rows = Math.ceil(height / SPACING) + 1;
      ox = (width - (cols - 1) * SPACING) * 0.5;
      oy = (height - (rows - 1) * SPACING) * 0.5;
      grid = new Float32Array(cols * rows);
    };

    const draw = (dt: number, now: number): boolean => {
      ctx.clearRect(0, 0, width, height);
      const pal = paletteRef.current;
      const reduced = reducedMotion.matches;

      if (!reduced) {
        for (let i = trails.length - 1; i >= 0; i--) {
          trails[i].age += dt;
          if (trails[i].age >= TRAIL_LIFE) trails.splice(i, 1);
        }
        for (let i = clicks.length - 1; i >= 0; i--) {
          if (((now - clicks[i].startTime) / 1000) * clicks[i].speed >= clicks[i].maxRadius) {
            clicks.splice(i, 1);
          }
        }
      }

      const ease = Math.min(1, dt * 11);
      const pR2 = POINTER_R * POINTER_R;
      let maxDelta = 0;

      for (let r = 0; r < rows; r++) {
        const py = oy + r * SPACING;
        for (let c = 0; c < cols; c++) {
          const px = ox + c * SPACING;
          const idx = r * cols + c;
          let target = 0;
          let clickBoost = 0;

          if (!reduced) {
            if (pointer.active) {
              const d2 = (px - pointer.x) ** 2 + (py - pointer.y) ** 2;
              if (d2 < pR2) { const n = 1 - Math.sqrt(d2) / POINTER_R; target = n * n; }
            }
            for (let k = 0; k < trails.length; k++) {
              const rp = trails[k];
              const diff = Math.abs(Math.hypot(px - rp.x, py - rp.y) - (16 + rp.age * TRAIL_SPEED));
              if (diff < TRAIL_BAND) {
                const bf = 1 - diff / TRAIL_BAND;
                const val = bf * bf * (1 - rp.age / TRAIL_LIFE) * rp.strength;
                if (val > target) target = val;
              }
            }
            for (let k = 0; k < clicks.length; k++) {
              const cr = clicks[k];
              const ringR = Math.max(0, ((now - cr.startTime) / 1000) * cr.speed);
              const diff = Math.abs(Math.hypot(px - cr.x, py - cr.y) - ringR);
              if (diff < CLICK_BAND) {
                const boost = 0.5 * (1 + Math.cos((Math.PI * diff) / CLICK_BAND)) * Math.max(0, 1 - ringR / cr.maxRadius);
                if (boost > clickBoost) clickBoost = boost;
              }
            }
          }

          const cur = reduced ? 0 : grid[idx];
          const next = reduced ? 0 : cur + (target - cur) * ease;
          maxDelta = Math.max(maxDelta, Math.abs(next - cur));
          const t = next < 0.001 ? 0 : next;
          grid[idx] = t;

          const ct = Math.min(1, Math.max(t, clickBoost * 1.15));
          const red = Math.round(pal.baseRgb[0] + (pal.glowRgb[0] - pal.baseRgb[0]) * ct);
          const grn = Math.round(pal.baseRgb[1] + (pal.glowRgb[1] - pal.baseRgb[1]) * ct);
          const blu = Math.round(pal.baseRgb[2] + (pal.glowRgb[2] - pal.baseRgb[2]) * ct);
          const alpha = pal.baseAlpha + (pal.glowAlpha - pal.baseAlpha) * ct;
          ctx.fillStyle = `rgba(${red},${grn},${blu},${alpha.toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(px, py, BASE_R + (MAX_R - BASE_R) * t + CLICK_BOOST_R * clickBoost, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      return !reduced && (trails.length > 0 || clicks.length > 0 || maxDelta > 0.0015);
    };

    const tick = (ts: number) => {
      rafId = null;
      if (document.hidden) return;
      const dt = lastTs > 0 ? Math.min(0.05, (ts - lastTs) / 1000) : 0.016;
      lastTs = ts;
      if (draw(dt, ts)) rafId = window.requestAnimationFrame(tick);
      else lastTs = 0;
    };

    const wake = () => {
      if (document.hidden) return;
      if (reducedMotion.matches) { draw(0.016, performance.now()); return; }
      if (rafId === null) { lastTs = 0; rafId = window.requestAnimationFrame(tick); }
    };

    wakeRef.current = wake;
    rebuild();
    draw(0.016, performance.now());

    const onMove = (e: PointerEvent) => {
      pointer.x = e.clientX; pointer.y = e.clientY; pointer.active = true;
      const dist = Math.hypot(e.clientX - lastTrail.x, e.clientY - lastTrail.y);
      if (dist >= 18) {
        lastTrail.x = e.clientX; lastTrail.y = e.clientY;
        trails.push({ x: e.clientX, y: e.clientY, age: 0, strength: Math.min(0.75, 0.28 + dist / 140) });
        if (trails.length > 14) trails.shift();
      }
      wake();
    };
    const onDown = (e: PointerEvent) => {
      if (reducedMotion.matches) return;
      clicks.push({ x: e.clientX, y: e.clientY, startTime: performance.now(), maxRadius: CLICK_MAX_R, speed: CLICK_SPEED });
      if (clicks.length > 6) clicks.shift();
      wake();
    };
    const onLeave = () => { pointer.active = false; wake(); };
    const onResize = () => { rebuild(); draw(0.016, performance.now()); };
    const onVis = () => {
      if (document.hidden && rafId !== null) { window.cancelAnimationFrame(rafId); rafId = null; }
      else if (!document.hidden) wake();
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("pointerdown", onDown, { passive: true });
    window.addEventListener("pointerleave", onLeave);
    window.addEventListener("blur", onLeave);
    window.addEventListener("resize", onResize, { passive: true });
    document.addEventListener("visibilitychange", onVis);
    return () => {
      wakeRef.current = null;
      if (rafId !== null) window.cancelAnimationFrame(rafId);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointerleave", onLeave);
      window.removeEventListener("blur", onLeave);
      window.removeEventListener("resize", onResize);
      document.removeEventListener("visibilitychange", onVis);
    };
  }, []);

  return (
    <>
      <div aria-hidden="true" className="wasat-ambient-wash fixed inset-0 pointer-events-none z-0" />
      <canvas ref={canvasRef} aria-hidden="true" className="fixed inset-0 pointer-events-none z-0" />
    </>
  );
};
