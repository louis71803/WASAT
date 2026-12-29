import type { IkiMotion, IkiPlayer, IkiView } from "@ikijs/engine";
import type { IkiModel, IkiPart, StandardParameter } from "@ikijs/format";
import type { AvatarFramingOverride, AvatarFxOverrides } from "@/api/avatarAssets";

export interface LookupMaps {
  expressions: Map<string, string>;
  motions: Map<string, string>;
  loops: Map<string, string>;
  parameters: Map<string, string>;
  mouthOpenId: string;
}

export const clamp = (v: number, lo: number, hi: number): number => Math.max(lo, Math.min(hi, v));
export const toCaseMap = (keys: readonly string[]): Map<string, string> =>
  new Map(keys.map((k) => [k.toLowerCase(), k]));

export function buildLookupMaps(model: IkiModel, stdParam: typeof StandardParameter): LookupMaps {
  return {
    expressions: toCaseMap((model.expressions ?? []).map((e) => e.id)),
    motions: toCaseMap(Object.keys(model.motions ?? {})),
    loops: toCaseMap(Object.keys(model.loops ?? {})),
    parameters: toCaseMap((model.parameters ?? []).map((p) => p.id)),
    mouthOpenId: stdParam.MouthOpen,
  };
}

export function partBounds(p: IkiPart): { minX: number; maxX: number; minY: number; maxY: number } {
  if (p.mesh?.vertices?.length) {
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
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
    minX: p.transform.x - p.width / 2, maxX: p.transform.x + p.width / 2,
    minY: p.transform.y - p.height / 2, maxY: p.transform.y + p.height / 2,
  };
}

export function computeAvatarView(
  model: IkiModel,
  override?: AvatarFramingOverride | null
): IkiView {
  const cw = model.canvas.width;
  const ch = model.canvas.height;
  const facePart = model.parts.find((p) => p.id.toLowerCase() === "face");
  let baseView: IkiView;

  if (!facePart) {
    const size = Math.min(cw, ch) * 0.72;
    baseView = { x: 0, y: ch * 0.16, width: size, height: size };
  } else {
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
    const size = ch > cw * 1.2
      ? clamp(headSpan * 1.46, cw * 0.52, cw * 0.85)
      : clamp(Math.max(headSpan * 1.35, cw * 0.72), cw * 0.58, cw * 0.9);
    baseView = {
      x: ((fb.minX + fb.maxX) / 2) * 0.4,
      y: headTop + size * 0.055 - size / 2,
      width: size,
      height: size,
    };
  }
  if (!override) return baseView;
  const size = typeof override.size === "number" && Number.isFinite(override.size) && override.size > 0
    ? override.size : baseView.width;
  const x = typeof override.x === "number" && Number.isFinite(override.x) ? override.x : baseView.x;
  const y = typeof override.y === "number" && Number.isFinite(override.y) ? override.y : baseView.y;
  return { x, y, width: size, height: size };
}

export function applyResolvedExpression(
  motion: IkiMotion,
  lookup: LookupMaps,
  expression: string | null,
  defaultExpression?: string | null
): void {
  const target = expression ?? defaultExpression ?? null;
  if (!target) { motion.stopExpression(); return; }
  const exact = lookup.expressions.get(target.toLowerCase());
  if (exact) { motion.playExpression(exact); return; }
  if (expression && defaultExpression) {
    const exactDef = lookup.expressions.get(defaultExpression.toLowerCase());
    if (exactDef) { motion.playExpression(exactDef); return; }
  }
  motion.stopExpression();
}

export function stepSmoothParameters(
  player: IkiPlayer,
  lookup: LookupMaps,
  fxOverrides: AvatarFxOverrides,
  smoothFx: Map<string, number>,
  mouthOpen: number,
  prevSmoothMouth: number
): number {
  const fxKeys = new Set<string>([...Object.keys(fxOverrides), ...smoothFx.keys()]);
  for (const rawId of fxKeys) {
    const exactId = lookup.parameters.get(rawId.toLowerCase());
    if (!exactId) continue;
    const target = clamp(fxOverrides[rawId] ?? 0, 0, 1);
    const nextVal = (smoothFx.get(rawId) ?? 0) + (target - (smoothFx.get(rawId) ?? 0)) * 0.22;
    if (target > 0.001 || nextVal > 0.002) {
      smoothFx.set(rawId, nextVal);
      player.setParameter(exactId, nextVal);
    } else {
      smoothFx.delete(rawId);
    }
  }
  const targetMouth = clamp(mouthOpen, 0, 1);
  const nextMouth = prevSmoothMouth + (targetMouth - prevSmoothMouth) * 0.3;
  if (targetMouth > 0.001 || nextMouth > 0.002) {
    player.setParameter(lookup.mouthOpenId, nextMouth);
    return nextMouth;
  }
  return 0;
}

export function computePointerGaze(
  el: HTMLElement,
  clientX: number,
  clientY: number
): { x: number; y: number } | null {
  const rect = el.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) return null;
  const radius = Math.max(180, Math.min(window.innerWidth, window.innerHeight) * 0.38);
  return {
    x: clamp((clientX - (rect.left + rect.width / 2)) / radius, -1, 1),
    y: clamp(-((clientY - (rect.top + rect.height / 2)) / radius), -1, 1),
  };
}

export interface SupersampleLayout {
  renderW: number;
  renderH: number;
  scaleX: number;
  scaleY: number;
  active: boolean;
}

const TARGET_MIN_BUFFER_PX = 320;
const MAX_BUFFER_PX = 480;

export function computeSupersampleLayout(
  cssW: number,
  cssH: number,
  dprRaw: number
): SupersampleLayout {
  if (cssW <= 0 || cssH <= 0) {
    return { renderW: 0, renderH: 0, scaleX: 1, scaleY: 1, active: false };
  }
  const dpr = Number.isFinite(dprRaw) && dprRaw > 0 ? dprRaw : 1;
  const minSide = Math.min(cssW, cssH);
  const maxSide = Math.max(cssW, cssH);
  const desiredFactor = TARGET_MIN_BUFFER_PX / Math.max(minSide * dpr, 1);
  const maxFactor = MAX_BUFFER_PX / Math.max(maxSide * dpr, 1);
  const factor = clamp(Math.min(desiredFactor, maxFactor), 1, 8);
  if (factor <= 1.02) {
    return { renderW: Math.round(cssW), renderH: Math.round(cssH), scaleX: 1, scaleY: 1, active: false };
  }
  const renderW = Math.max(1, Math.round(cssW * factor));
  const renderH = Math.max(1, Math.round(cssH * factor));
  return {
    renderW,
    renderH,
    scaleX: cssW / renderW,
    scaleY: cssH / renderH,
    active: true,
  };
}
