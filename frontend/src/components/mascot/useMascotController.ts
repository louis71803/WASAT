import { useCallback, useEffect, useRef, useState } from "react";
import type { NavTab } from "@/components/layout/Sidebar";
import { MASCOT_SIZE_PX } from "@/components/mascot/mascotPalettes";
import type { MascotFacing, MascotVisualState } from "@/components/mascot/MascotSpriteSvg";
import {
  clampRailX, collectVisibleMascotRails, findFreshRail,
  pickPreferredRail, railFootTopY, type MascotRail,
} from "@/components/mascot/mascotRails";
import {
  createInitialSim,
  HOP_DURATION_SEC,
  randRange,
  stepMascotSim,
  type MascotSimState,
} from "@/components/mascot/mascotTick";

interface UseMascotControllerArgs {
  enabled: boolean;
  activeTab: NavTab;
  guideMode?: boolean;
  reducedMotion: boolean;
  isAgentThinking: boolean;
  celebrationSeq: number;
  layoutHint: string;
}

export function useMascotController({
  enabled, activeTab, guideMode = false, reducedMotion, isAgentThinking, celebrationSeq, layoutHint,
}: UseMascotControllerArgs) {
  const actorRef = useRef<HTMLButtonElement | null>(null);
  const [visible, setVisible] = useState(false);
  const [visualState, setVisualState] = useState<MascotVisualState>("idle");
  const [facing, setFacing] = useState<MascotFacing>("right");
  const [isBlinking, setIsBlinking] = useState(false);
  const [reactBurstKey, setReactBurstKey] = useState(0);

  const mouseRef = useRef<{ x: number; y: number } | null>(null);
  const lastActivityRef = useRef<number>(Date.now());
  const thinkingRef = useRef(isAgentThinking);
  const activeTabRef = useRef(activeTab);
  const guideModeRef = useRef(guideMode);
  const prevCelebrationRef = useRef(celebrationSeq);
  const simRef = useRef<MascotSimState>(createInitialSim());

  thinkingRef.current = isAgentThinking;
  activeTabRef.current = activeTab;
  guideModeRef.current = guideMode;

  const paintTransform = useCallback((x: number, y: number) => {
    const el = actorRef.current;
    if (el) el.style.transform = `translate3d(${Math.round(x)}px, ${Math.round(y)}px, 0)`;
  }, []);

  const setMode = useCallback((next: MascotVisualState) => {
    if (simRef.current.mode !== next) { simRef.current.mode = next; setVisualState(next); }
  }, []);

  const setDir = useCallback((next: MascotFacing) => {
    if (simRef.current.facing !== next) { simRef.current.facing = next; setFacing(next); }
  }, []);

  const isGuideRail = (id: string) => id === "demo-card" || id === "tour-card";

  const startHopTo = useCallback((targetRail: MascotRail, durationSec = HOP_DURATION_SEC) => {
    const s = simRef.current;
    const desiredX =
      isGuideRail(targetRail.id)
        ? clampRailX(targetRail, (targetRail.minX + targetRail.maxX - MASCOT_SIZE_PX) * 0.72)
        : clampRailX(targetRail, s.x + randRange(-80, 80));
    Object.assign(s, {
      hopFromX: s.x, hopFromY: s.y, hopToX: desiredX, hopToY: railFootTopY(targetRail.y),
      hopElapsed: 0, hopDuration: durationSec, hopTargetRail: targetRail,
      nextHopAt: Date.now() + randRange(35000, 65000),
    });
    if (Math.abs(desiredX - s.x) > 4) setDir(desiredX >= s.x ? "right" : "left");
    setMode("hop");
  }, [setDir, setMode]);

  const placeOnRail = useCallback((rail: MascotRail, keepX: boolean) => {
    const s = simRef.current;
    const nextX = clampRailX(rail, keepX ? s.x : (rail.minX + rail.maxX - MASCOT_SIZE_PX) * 0.5);
    const nextY = railFootTopY(rail.y);
    Object.assign(s, { rail, x: nextX, y: nextY, targetX: nextX, ready: true });
    paintTransform(nextX, nextY);
    setVisible(true);
  }, [paintTransform]);

  const syncRails = useCallback((preferTabRail: boolean) => {
    const rails = collectVisibleMascotRails();
    if (rails.length === 0) return;
    const s = simRef.current;
    const hasGuideRail = rails.some((r) => isGuideRail(r.id));
    // During brief guide card handoff (e.g. Demo -> Settings loading), hold steady instead of hopping to window-bottom
    if (guideModeRef.current && !hasGuideRail && s.ready && s.rail && isGuideRail(s.rail.id)) {
      return;
    }
    if (!s.ready || !s.rail || preferTabRail || reducedMotion) {
      const target = pickPreferredRail(rails, activeTabRef.current);
      if (!target) return;
      const targetY = railFootTopY(target.y);
      const targetMidX = clampRailX(target, (target.minX + target.maxX - MASCOT_SIZE_PX) * 0.72);
      const movedFar = Math.hypot(targetMidX - s.x, targetY - s.y) > 28;
      if (s.ready && !reducedMotion && s.rail && (s.rail.id !== target.id || (isGuideRail(target.id) && movedFar))) {
        startHopTo(target, isGuideRail(target.id) ? 0.78 : HOP_DURATION_SEC);
      } else {
        placeOnRail(target, false);
      }
      return;
    }
    if (s.mode === "hop" && s.hopTargetRail) {
      const freshTarget = findFreshRail(rails, s.hopTargetRail.id) ?? pickPreferredRail(rails, activeTabRef.current);
      if (freshTarget) {
        const nextToX = isGuideRail(freshTarget.id)
          ? clampRailX(freshTarget, (freshTarget.minX + freshTarget.maxX - MASCOT_SIZE_PX) * 0.72)
          : clampRailX(freshTarget, s.hopToX);
        const nextToY = railFootTopY(freshTarget.y);
        s.hopTargetRail = freshTarget;
        if (!isGuideRail(freshTarget.id) || Math.hypot(nextToX - s.hopToX, nextToY - s.hopToY) > 18) {
          s.hopToX = nextToX;
          s.hopToY = nextToY;
        }
      }
      return;
    }
    const fresh = findFreshRail(rails, s.rail.id);
    if (fresh) {
      const nextX = clampRailX(fresh, s.x);
      const nextY = railFootTopY(fresh.y);
      if (isGuideRail(fresh.id) && !reducedMotion && Math.hypot(nextX - s.x, nextY - s.y) > 28) {
        startHopTo(fresh, 0.78);
        return;
      }
      Object.assign(s, {
        rail: fresh, x: nextX, targetX: clampRailX(fresh, s.targetX), y: nextY,
      });
      paintTransform(s.x, s.y);
    } else {
      const fallback =
        findFreshRail(rails, "demo-card") ??
        findFreshRail(rails, "tour-card") ??
        findFreshRail(rails, "window-bottom") ??
        rails[0];
      startHopTo(fallback, isGuideRail(fallback.id) ? 0.78 : 0.66);
    }
  }, [paintTransform, placeOnRail, reducedMotion, startHopTo]);

  const poke = useCallback(() => {
    if (!enabled) return;
    lastActivityRef.current = Date.now();
    simRef.current.modeTimer = 0.95;
    simRef.current.mouseCooldownUntil = Date.now() + 2500;
    setReactBurstKey((k) => k + 1);
    setMode("react");
  }, [enabled, setMode]);

  useEffect(() => {
    if (!enabled || celebrationSeq === prevCelebrationRef.current) return;
    prevCelebrationRef.current = celebrationSeq;
    poke();
  }, [celebrationSeq, enabled, poke]);

  useEffect(() => {
    if (!enabled) return;
    const rafId = window.requestAnimationFrame(() => syncRails(true));
    const tId = window.setTimeout(() => syncRails(true), 140);
    return () => { window.cancelAnimationFrame(rafId); window.clearTimeout(tId); };
  }, [activeTab, enabled, syncRails]);

  useEffect(() => {
    if (!enabled) return;
    const rafId = window.requestAnimationFrame(() => syncRails(false));
    const tId = window.setTimeout(() => syncRails(false), 220);
    return () => { window.cancelAnimationFrame(rafId); window.clearTimeout(tId); };
  }, [enabled, layoutHint, syncRails]);

  useEffect(() => {
    if (!enabled || reducedMotion) return;
    let blinkTimer: number | null = null;
    let unblinkTimer: number | null = null;
    const schedule = () => {
      blinkTimer = window.setTimeout(() => {
        const m = simRef.current.mode;
        if (!document.hidden && (m === "idle" || m === "walk")) {
          setIsBlinking(true);
          unblinkTimer = window.setTimeout(() => setIsBlinking(false), 130);
        }
        schedule();
      }, randRange(3500, 6500));
    };
    schedule();
    return () => {
      if (blinkTimer !== null) window.clearTimeout(blinkTimer);
      if (unblinkTimer !== null) window.clearTimeout(unblinkTimer);
    };
  }, [enabled, reducedMotion]);

  useEffect(() => {
    if (!enabled) { setVisible(false); simRef.current.ready = false; return; }
    let syncRaf: number | null = null;
    const scheduleSync = () => {
      if (syncRaf !== null) return;
      syncRaf = window.requestAnimationFrame(() => { syncRaf = null; syncRails(false); });
    };
    const wakeIfSleeping = () => {
      lastActivityRef.current = Date.now();
      if (simRef.current.mode === "sleep") { simRef.current.modeTimer = 2.0; setMode("idle"); }
    };
    const onPointerMove = (e: PointerEvent) => { mouseRef.current = { x: e.clientX, y: e.clientY }; wakeIfSleeping(); };

    window.addEventListener("resize", scheduleSync, { passive: true });
    window.addEventListener("scroll", scheduleSync, { passive: true, capture: true });
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("keydown", wakeIfSleeping, { passive: true });
    window.addEventListener("click", wakeIfSleeping, { passive: true });

    let rafId: number | null = null;
    let lastTs = 0;
    const tick = (ts: number) => {
      if (document.hidden) { rafId = null; lastTs = 0; return; }
      const dt = lastTs ? Math.min(0.05, (ts - lastTs) / 1000) : 0;
      lastTs = ts;
      stepMascotSim(simRef.current, {
        dt, now: Date.now(), mouse: mouseRef.current, lastActivityAt: lastActivityRef.current,
        isThinking: thinkingRef.current, activeTab: activeTabRef.current,
        paint: paintTransform, setMode, setDir, startHopTo,
      });
      rafId = window.requestAnimationFrame(tick);
    };
    const startLoop = () => { if (!reducedMotion && !document.hidden && rafId === null) rafId = window.requestAnimationFrame(tick); };
    const onVis = () => {
      if (document.hidden && rafId !== null) { window.cancelAnimationFrame(rafId); rafId = null; lastTs = 0; }
      else startLoop();
    };
    document.addEventListener("visibilitychange", onVis);
    startLoop();
    return () => {
      if (rafId !== null) window.cancelAnimationFrame(rafId);
      if (syncRaf !== null) window.cancelAnimationFrame(syncRaf);
      document.removeEventListener("visibilitychange", onVis);
      window.removeEventListener("resize", scheduleSync);
      window.removeEventListener("scroll", scheduleSync, true);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("keydown", wakeIfSleeping);
      window.removeEventListener("click", wakeIfSleeping);
    };
  }, [enabled, paintTransform, reducedMotion, setDir, setMode, startHopTo, syncRails]);

  return { actorRef, visible, visualState, facing, isBlinking, reactBurstKey, poke };
}
