import React, { useEffect, useRef } from "react";
import type { IkiMotion, IkiPlayer, IkiView } from "@ikijs/engine";
import type { IkiModel, IkiPart } from "@ikijs/format";
import { loadIkiModelJsonText, type AvatarFxOverrides } from "@/api/avatarAssets";
import { loadIkiRuntime, type IkiRuntimeChannel, type IkiRuntimeResult } from "@/api/ikiRuntime";
import { usePrefersReducedMotion } from "@/components/common/useAvatarMotion";

export type AvatarFramingMode = "avatar" | "full";

interface Props {
  ikiUrl: string;
  runtimeChannel: IkiRuntimeChannel;
  expression: string | null;
  loop: string;
  motionQueue: { id: string; seq: number } | null;
  fxOverrides: AvatarFxOverrides;
  mouthOpen: number;
  eyeTrackingEnabled: boolean;
  framing?: AvatarFramingMode;
  onRuntimeStatus?: (result: IkiRuntimeResult) => void;
  onError?: () => void;
  className?: string;
}

interface LookupMaps {
  expressions: Map<string, string>;
  motions: Map<string, string>;
  loops: Map<string, string>;
  parameters: Map<string, string>;
  mouthOpenId: string;
}

const clamp = (v: number, lo: number, hi: number): number => Math.max(lo, Math.min(hi, v));
const toCaseMap = (keys: readonly string[]): Map<string, string> =>
  new Map(keys.map((k) => [k.toLowerCase(), k]));

function partBounds(p: IkiPart): { minX: number; maxX: number; minY: number; maxY: number } {
  if (p.mesh?.vertices?.length) {
    let minX = Infinity; let maxX = -Infinity; let minY = Infinity; let maxY = -Infinity;
    const sx = p.transform.scaleX ?? 1;
    const sy = p.transform.scaleY ?? 1;
    for (let i = 0; i < p.mesh.vertices.length; i += 2) {
      const x = p.transform.x + p.mesh.vertices[i] * p.width * sx;
      const y = p.transform.y + p.mesh.vertices[i + 1] * p.height * sy;
      if (x < minX) minX = x; if (x > maxX) maxX = x;
      if (y < minY) minY = y; if (y > maxY) maxY = y;
    }
    if (Number.isFinite(minX)) return { minX, maxX, minY, maxY };
  }
  return {
    minX: p.transform.x - p.width / 2,
    maxX: p.transform.x + p.width / 2,
    minY: p.transform.y - p.height / 2,
    maxY: p.transform.y + p.height / 2,
  };
}

function computeAvatarView(model: IkiModel): IkiView {
  const cw = model.canvas.width;
  const ch = model.canvas.height;
  const facePart = model.parts.find((p) => p.id.toLowerCase() === "face");
  if (!facePart) {
    const size = Math.min(cw, ch) * 0.72;
    return { x: 0, y: ch * 0.16, width: size, height: size };
  }
  const fb = partBounds(facePart);
  let headTop = fb.maxY;
  for (const p of model.parts) {
    const id = p.id.toLowerCase();
    if (id.includes("hair_back") || id.includes("hair_front") || id.includes("head")) {
      const b = partBounds(p);
      if (b.maxY > headTop) headTop = b.maxY;
    }
  }
  const headSpan = Math.max(100, headTop - fb.minY);
  const size = clamp(Math.max(headSpan * 1.35, cw * 0.72), cw * 0.58, cw * 0.9);
  const centerY = headTop + size * 0.055 - size / 2;
  const centerX = ((fb.minX + fb.maxX) / 2) * 0.4;
  return { x: centerX, y: centerY, width: size, height: size };
}

export const IkiAvatarCanvas: React.FC<Props> = ({
  ikiUrl,
  runtimeChannel,
  expression,
  loop,
  motionQueue,
  fxOverrides,
  mouthOpen,
  eyeTrackingEnabled,
  framing = "avatar",
  onRuntimeStatus,
  onError,
  className = "",
}) => {
  const reducedMotion = usePrefersReducedMotion();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const playerRef = useRef<IkiPlayer | null>(null);
  const motionRef = useRef<IkiMotion | null>(null);
  const lookupRef = useRef<LookupMaps | null>(null);
  const avatarViewRef = useRef<IkiView | null>(null);

  const liveRef = useRef({ expression, loop, fxOverrides, mouthOpen, eyeTrackingEnabled, reducedMotion, framing });
  liveRef.current = { expression, loop, fxOverrides, mouthOpen, eyeTrackingEnabled, reducedMotion, framing };
  const cbRef = useRef({ onRuntimeStatus, onError });
  cbRef.current = { onRuntimeStatus, onError };

  useEffect(() => {
    const player = playerRef.current;
    if (!player) return;
    player.setView(framing === "avatar" && avatarViewRef.current ? avatarViewRef.current : undefined);
    player.renderFrame();
  }, [framing]);

  useEffect(() => {
    const motion = motionRef.current;
    const lookup = lookupRef.current;
    if (!motion || !lookup) return;
    if (!expression) { motion.stopExpression(); return; }
    const exact = lookup.expressions.get(expression.toLowerCase());
    if (exact) motion.playExpression(exact);
    else motion.stopExpression();
  }, [expression]);

  useEffect(() => {
    const motion = motionRef.current;
    const lookup = lookupRef.current;
    if (!motion || !lookup) return;
    motion.setLoop(lookup.loops.get(loop.toLowerCase()) ?? "Idle");
  }, [loop]);

  useEffect(() => {
    const motion = motionRef.current;
    const lookup = lookupRef.current;
    if (!motion || !lookup || !motionQueue) return;
    const exact = lookup.motions.get(motionQueue.id.toLowerCase());
    if (exact) motion.playMotion(exact, 0);
  }, [motionQueue]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let cancelled = false;
    let rafId: number | null = null;
    let isVisible = true;
    let pointerActive = false;
    let targetX = 0; let targetY = 0; let smoothX = 0; let smoothY = 0; let smoothMouth = 0;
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

      const fxKeys = new Set<string>([...Object.keys(cur.fxOverrides), ...smoothFx.keys()]);
      for (const rawId of fxKeys) {
        const exactId = lookup.parameters.get(rawId.toLowerCase());
        if (!exactId) continue;
        const target = clamp(cur.fxOverrides[rawId] ?? 0, 0, 1);
        const nextVal = (smoothFx.get(rawId) ?? 0) + (target - (smoothFx.get(rawId) ?? 0)) * 0.22;
        if (target > 0.001 || nextVal > 0.002) {
          smoothFx.set(rawId, nextVal);
          player.setParameter(exactId, nextVal);
        } else {
          smoothFx.delete(rawId);
        }
      }

      const targetMouth = clamp(cur.mouthOpen, 0, 1);
      smoothMouth += (targetMouth - smoothMouth) * 0.3;
      if (targetMouth > 0.001 || smoothMouth > 0.002) {
        player.setParameter(lookup.mouthOpenId, smoothMouth);
      } else {
        smoothMouth = 0;
      }
      player.renderFrame();
      rafId = window.requestAnimationFrame(tick);
    };

    const ensureLoop = () => { if (canRun() && player && motion && rafId === null) rafId = window.requestAnimationFrame(tick); };
    const pauseLoop = () => { if (rafId !== null) { window.cancelAnimationFrame(rafId); rafId = null; } };

    const onPointerMove = (e: PointerEvent) => {
      if (!liveRef.current.eyeTrackingEnabled || liveRef.current.reducedMotion) return;
      const rect = canvas.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const radius = Math.max(180, Math.min(window.innerWidth, window.innerHeight) * 0.38);
      targetX = clamp((e.clientX - (rect.left + rect.width / 2)) / radius, -1, 1);
      targetY = clamp(-((e.clientY - (rect.top + rect.height / 2)) / radius), -1, 1);
      pointerActive = true;
    };
    const onPointerReset = () => { pointerActive = false; targetX = 0; targetY = 0; };
    const onVisibility = () => (canRun() ? ensureLoop() : pauseLoop());

    const resizeObs = new ResizeObserver(() => { if (player && !cancelled) player.renderFrame(); });
    resizeObs.observe(canvas);

    const io = new IntersectionObserver(
      (entries) => {
        isVisible = entries.some((entry) => entry.isIntersecting);
        if (canRun()) ensureLoop(); else pauseLoop();
      },
      { threshold: 0.01 }
    );
    io.observe(canvas);

    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("blur", onPointerReset);
    document.addEventListener("mouseleave", onPointerReset);
    document.addEventListener("visibilitychange", onVisibility);

    void (async () => {
      try {
        const [rtRes, jsonText] = await Promise.all([loadIkiRuntime(runtimeChannel), loadIkiModelJsonText(ikiUrl)]);
        if (cancelled) return;
        cbRef.current.onRuntimeStatus?.(rtRes);

        const model = rtRes.runtime.loadIkiModel(jsonText);
        const createdPlayer = new rtRes.runtime.IkiPlayer(canvas);
        player = createdPlayer;
        playerRef.current = createdPlayer;

        const computedView = computeAvatarView(model);
        avatarViewRef.current = computedView;
        if (liveRef.current.framing === "avatar") createdPlayer.setView(computedView);

        const loadRes = await createdPlayer.load(model);
        if (cancelled || loadRes.superseded) { createdPlayer.destroy(); return; }

        const createdMotion = new rtRes.runtime.IkiMotion(
          model,
          (id) => createdPlayer.getParameter(id),
          (id, v) => createdPlayer.setParameter(id, v)
        );
        motion = createdMotion;
        motionRef.current = createdMotion;

        lookup = {
          expressions: toCaseMap((model.expressions ?? []).map((e) => e.id)),
          motions: toCaseMap(Object.keys(model.motions ?? {})),
          loops: toCaseMap(Object.keys(model.loops ?? {})),
          parameters: toCaseMap((model.parameters ?? []).map((p) => p.id)),
          mouthOpenId: rtRes.runtime.StandardParameter.MouthOpen,
        };
        lookupRef.current = lookup;

        const init = liveRef.current;
        createdMotion.setLoop(lookup.loops.get(init.loop.toLowerCase()) ?? "Idle");
        if (init.expression) {
          const exactExpr = lookup.expressions.get(init.expression.toLowerCase());
          if (exactExpr) createdMotion.playExpression(exactExpr);
        }
        createdMotion.update(performance.now());
        createdPlayer.renderFrame();
        ensureLoop();
      } catch {
        if (!cancelled) cbRef.current.onError?.();
      }
    })();

    return () => {
      cancelled = true;
      pauseLoop();
      resizeObs.disconnect();
      io.disconnect();
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("blur", onPointerReset);
      document.removeEventListener("mouseleave", onPointerReset);
      document.removeEventListener("visibilitychange", onVisibility);
      playerRef.current = null;
      motionRef.current = null;
      lookupRef.current = null;
      avatarViewRef.current = null;
      if (player) { player.cancelLoad(); player.destroy(); }
    };
  }, [ikiUrl, runtimeChannel]);

  return (
    <canvas
      key={`${ikiUrl}::${runtimeChannel}`}
      ref={canvasRef}
      className={`block w-full h-full select-none pointer-events-none ${className}`}
    />
  );
};
