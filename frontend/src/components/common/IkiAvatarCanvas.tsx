import React, { useEffect, useRef, useState } from "react";
import type { IkiMotion, IkiPlayer, IkiView } from "@ikijs/engine";
import type { IkiModel } from "@ikijs/format";
import {
  loadParsedIkiModel,
  type AvatarFramingOverride,
  type AvatarFxOverrides,
} from "@/api/avatarAssets";
import { loadIkiRuntime, type IkiRuntimeChannel, type IkiRuntimeResult } from "@/api/ikiRuntime";
import {
  applyResolvedExpression,
  buildLookupMaps,
  computeAvatarView,
  computePointerGaze,
  computeSupersampleLayout,
  stepSmoothParameters,
  type LookupMaps,
  type SupersampleLayout,
} from "@/components/common/ikiFraming";
import { usePrefersReducedMotion } from "@/components/common/useAvatarMotion";

export type AvatarFramingMode = "avatar" | "full";

interface Props {
  ikiUrl: string;
  runtimeChannel: IkiRuntimeChannel;
  expression: string | null;
  defaultExpression?: string | null;
  loop: string;
  motionQueue: { id: string; seq: number } | null;
  fxOverrides: AvatarFxOverrides;
  mouthOpen: number;
  eyeTrackingEnabled: boolean;
  framing?: AvatarFramingMode;
  framingOverride?: AvatarFramingOverride | null;
  onRuntimeStatus?: (result: IkiRuntimeResult) => void;
  onError?: () => void;
  className?: string;
}

const INACTIVE_LAYOUT: SupersampleLayout = { renderW: 0, renderH: 0, scaleX: 1, scaleY: 1, active: false };

export const IkiAvatarCanvas: React.FC<Props> = ({
  ikiUrl, runtimeChannel, expression, defaultExpression = null, loop, motionQueue,
  fxOverrides, mouthOpen, eyeTrackingEnabled, framing = "avatar", framingOverride = null,
  onRuntimeStatus, onError, className = "",
}) => {
  const reducedMotion = usePrefersReducedMotion();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const playerRef = useRef<IkiPlayer | null>(null);
  const motionRef = useRef<IkiMotion | null>(null);
  const modelRef = useRef<IkiModel | null>(null);
  const lookupRef = useRef<LookupMaps | null>(null);
  const avatarViewRef = useRef<IkiView | null>(null);
  const [ssLayout, setSsLayout] = useState<SupersampleLayout>(INACTIVE_LAYOUT);
  const [contextGen, setContextGen] = useState(0);

  const liveRef = useRef({
    expression, defaultExpression, loop, fxOverrides, mouthOpen,
    eyeTrackingEnabled, reducedMotion, framing, framingOverride,
  });
  liveRef.current = {
    expression, defaultExpression, loop, fxOverrides, mouthOpen,
    eyeTrackingEnabled, reducedMotion, framing, framingOverride,
  };
  const cbRef = useRef({ onRuntimeStatus, onError });
  cbRef.current = { onRuntimeStatus, onError };

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const syncLayout = () => {
      const rect = el.getBoundingClientRect();
      const next = computeSupersampleLayout(rect.width, rect.height, window.devicePixelRatio || 1);
      setSsLayout((prev) =>
        prev.active === next.active &&
        prev.renderW === next.renderW &&
        prev.renderH === next.renderH &&
        Math.abs(prev.scaleX - next.scaleX) < 0.001 &&
        Math.abs(prev.scaleY - next.scaleY) < 0.001
          ? prev
          : next
      );
    };
    syncLayout();
    const ro = new ResizeObserver(syncLayout);
    ro.observe(el);
    window.addEventListener("resize", syncLayout, { passive: true });
    return () => { ro.disconnect(); window.removeEventListener("resize", syncLayout); };
  }, []);

  useEffect(() => {
    const player = playerRef.current;
    if (!player) return;
    if (modelRef.current) avatarViewRef.current = computeAvatarView(modelRef.current, framingOverride);
    player.setView(framing === "avatar" && avatarViewRef.current ? avatarViewRef.current : undefined);
    player.renderFrame();
  }, [framing, framingOverride, ssLayout.renderW, ssLayout.renderH]);

  useEffect(() => {
    if (motionRef.current && lookupRef.current) {
      applyResolvedExpression(motionRef.current, lookupRef.current, expression, defaultExpression);
    }
  }, [expression, defaultExpression]);

  useEffect(() => {
    if (motionRef.current && lookupRef.current) {
      motionRef.current.setLoop(lookupRef.current.loops.get(loop.toLowerCase()) ?? "Idle");
    }
  }, [loop]);

  useEffect(() => {
    if (!motionRef.current || !lookupRef.current || !motionQueue) return;
    const exact = lookupRef.current.motions.get(motionQueue.id.toLowerCase());
    if (exact) motionRef.current.playMotion(exact, 0);
  }, [motionQueue]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container) return;
    let cancelled = false, isVisible = true, pointerActive = false;
    let rafId: number | null = null;
    let targetX = 0, targetY = 0, smoothX = 0, smoothY = 0, smoothMouth = 0;
    const smoothFx = new Map<string, number>();
    let player: IkiPlayer | null = null;
    let motion: IkiMotion | null = null;
    let lookup: LookupMaps | null = null;

    const canRun = () => !cancelled && isVisible && document.visibilityState === "visible";
    const tick = (now: number) => {
      rafId = null;
      if (!canRun() || !player || !motion || !lookup) return;
      const cur = liveRef.current;
      if (cur.eyeTrackingEnabled && !cur.reducedMotion && pointerActive) {
        smoothX += (targetX - smoothX) * 0.18;
        smoothY += (targetY - smoothY) * 0.18;
        motion.setGazeTarget(smoothX, smoothY);
      } else {
        motion.clearGazeTarget();
      }
      motion.update(now);
      smoothMouth = stepSmoothParameters(player, lookup, cur.fxOverrides, smoothFx, cur.mouthOpen, smoothMouth);
      player.renderFrame();
      rafId = window.requestAnimationFrame(tick);
    };
    const ensureLoop = () => { if (canRun() && player && motion && rafId === null) rafId = window.requestAnimationFrame(tick); };
    const pauseLoop = () => { if (rafId !== null) { window.cancelAnimationFrame(rafId); rafId = null; } };

    const onPointerMove = (e: PointerEvent) => {
      if (!liveRef.current.eyeTrackingEnabled || liveRef.current.reducedMotion) return;
      const gaze = computePointerGaze(container, e.clientX, e.clientY);
      if (!gaze) return;
      targetX = gaze.x; targetY = gaze.y; pointerActive = true;
    };
    const onPointerReset = () => { pointerActive = false; targetX = 0; targetY = 0; };
    const onVisibility = () => (canRun() ? ensureLoop() : pauseLoop());
    const onContextLost = (e: Event) => { e.preventDefault(); pauseLoop(); };
    const onContextRestored = () => { if (!cancelled) setContextGen((g) => g + 1); };

    const io = new IntersectionObserver(
      (entries) => { isVisible = entries.some((entry) => entry.isIntersecting); if (canRun()) ensureLoop(); else pauseLoop(); },
      { threshold: 0.01 }
    );
    io.observe(container);

    canvas.addEventListener("webglcontextlost", onContextLost);
    canvas.addEventListener("webglcontextrestored", onContextRestored);
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("blur", onPointerReset);
    document.addEventListener("mouseleave", onPointerReset);
    document.addEventListener("visibilitychange", onVisibility);

    void (async () => {
      try {
        const rtRes = await loadIkiRuntime(runtimeChannel);
        if (cancelled) return;
        cbRef.current.onRuntimeStatus?.(rtRes);

        const model = await loadParsedIkiModel(
          ikiUrl,
          rtRes.activeChannel,
          rtRes.runtime.loadIkiModel
        );
        if (cancelled) return;
        const createdPlayer = new rtRes.runtime.IkiPlayer(canvas);
        player = createdPlayer; playerRef.current = createdPlayer; modelRef.current = model;
        const computedView = computeAvatarView(model, liveRef.current.framingOverride);
        avatarViewRef.current = computedView;
        if (liveRef.current.framing === "avatar") createdPlayer.setView(computedView);

        const loadRes = await createdPlayer.load(model);
        if (cancelled || loadRes.superseded) { createdPlayer.destroy(); return; }

        const createdMotion = new rtRes.runtime.IkiMotion(
          model, (id) => createdPlayer.getParameter(id), (id, v) => createdPlayer.setParameter(id, v)
        );
        motion = createdMotion; motionRef.current = createdMotion;
        lookup = buildLookupMaps(model, rtRes.runtime.StandardParameter);
        lookupRef.current = lookup;

        const init = liveRef.current;
        createdMotion.setLoop(lookup.loops.get(init.loop.toLowerCase()) ?? "Idle");
        applyResolvedExpression(createdMotion, lookup, init.expression, init.defaultExpression);
        createdMotion.update(performance.now());
        createdPlayer.renderFrame();
        ensureLoop();
      } catch {
        if (!cancelled) cbRef.current.onError?.();
      }
    })();

    return () => {
      cancelled = true; pauseLoop(); io.disconnect();
      canvas.removeEventListener("webglcontextlost", onContextLost);
      canvas.removeEventListener("webglcontextrestored", onContextRestored);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("blur", onPointerReset);
      document.removeEventListener("mouseleave", onPointerReset);
      document.removeEventListener("visibilitychange", onVisibility);
      playerRef.current = null; motionRef.current = null; modelRef.current = null;
      lookupRef.current = null; avatarViewRef.current = null;
      if (player) { player.cancelLoad(); player.destroy(); }
    };
  }, [ikiUrl, runtimeChannel, contextGen]);

  const canvasStyle: React.CSSProperties | undefined = ssLayout.active
    ? {
        width: `${ssLayout.renderW}px`,
        height: `${ssLayout.renderH}px`,
        transform: `scale(${ssLayout.scaleX}, ${ssLayout.scaleY})`,
        transformOrigin: "top left",
        backfaceVisibility: "hidden",
        imageRendering: "auto",
      }
    : { imageRendering: "auto" };

  return (
    <div ref={containerRef} className={`relative w-full h-full overflow-hidden select-none pointer-events-none ${className}`}>
      <canvas
        key={`${ikiUrl}::${runtimeChannel}`}
        ref={canvasRef}
        style={canvasStyle}
        className={ssLayout.active ? "block absolute top-0 left-0" : "block w-full h-full"}
      />
    </div>
  );
};
