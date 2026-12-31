import type { NavTab } from "@/components/layout/Sidebar";
import { MASCOT_SIZE_PX } from "@/components/mascot/mascotPalettes";
import type { MascotFacing, MascotVisualState } from "@/components/mascot/MascotSpriteSvg";
import {
  clampRailX,
  collectVisibleMascotRails,
  pickWeightedNextRail,
  type MascotRail,
} from "@/components/mascot/mascotRails";

export interface MascotSimState {
  ready: boolean;
  rail: MascotRail | null;
  x: number;
  y: number;
  targetX: number;
  speed: number;
  mode: MascotVisualState;
  facing: MascotFacing;
  modeTimer: number;
  nextHopAt: number;
  mouseCooldownUntil: number;
  hopFromX: number;
  hopFromY: number;
  hopToX: number;
  hopToY: number;
  hopElapsed: number;
  hopDuration: number;
  hopTargetRail: MascotRail | null;
}

export interface MascotTickContext {
  dt: number;
  now: number;
  mouse: { x: number; y: number } | null;
  lastActivityAt: number;
  isThinking: boolean;
  activeTab: NavTab;
  paint: (x: number, y: number) => void;
  setMode: (next: MascotVisualState) => void;
  setDir: (next: MascotFacing) => void;
  startHopTo: (targetRail: MascotRail) => void;
}

export const HOP_DURATION_SEC = 0.52;
export const randRange = (min: number, max: number): number =>
  min + Math.random() * (max - min);

export function createInitialSim(): MascotSimState {
  return {
    ready: false, rail: null, x: 140, y: 200, targetX: 140, speed: 30,
    mode: "idle", facing: "right", modeTimer: 3.5, nextHopAt: Date.now() + 45000,
    mouseCooldownUntil: 0, hopFromX: 0, hopFromY: 0, hopToX: 0, hopToY: 0,
    hopElapsed: 0, hopDuration: HOP_DURATION_SEC, hopTargetRail: null,
  };
}

function isLateNight(): boolean {
  const d = new Date();
  const mins = d.getHours() * 60 + d.getMinutes();
  return mins >= 23 * 60 + 30 || mins <= 5 * 60 + 30;
}

export function stepMascotSim(s: MascotSimState, ctx: MascotTickContext): void {
  if (!s.ready || !s.rail) return;

  if (s.mode === "hop") {
    s.hopElapsed += ctx.dt;
    const dur = Math.max(0.2, s.hopDuration || HOP_DURATION_SEC);
    const t = Math.min(1, s.hopElapsed / dur);
    const easeT = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    const span = Math.hypot(s.hopToX - s.hopFromX, s.hopToY - s.hopFromY);
    const arcLift =
      Math.sin(t * Math.PI) *
      Math.min(78, Math.max(28, span * 0.18 + 26));
    s.x = s.hopFromX + (s.hopToX - s.hopFromX) * easeT;
    s.y = s.hopFromY + (s.hopToY - s.hopFromY) * easeT - arcLift;
    ctx.paint(s.x, s.y);
    if (t >= 1) {
      if (s.hopTargetRail) s.rail = s.hopTargetRail;
      s.x = s.hopToX;
      s.y = s.hopToY;
      s.hopTargetRail = null;
      s.modeTimer = randRange(3.5, 6.0);
      ctx.paint(s.x, s.y);
      ctx.setMode("idle");
    }
    return;
  }

  if (s.mode === "react") {
    s.modeTimer -= ctx.dt;
    if (s.modeTimer <= 0) {
      s.modeTimer = randRange(3.5, 6.5);
      ctx.setMode("idle");
    }
    return;
  }

  const idleSec = (ctx.now - ctx.lastActivityAt) / 1000;
  const sleepThreshold = isLateNight() ? 60 : 180;
  if (idleSec >= sleepThreshold && !ctx.isThinking) {
    ctx.setMode("sleep");
    return;
  }

  if (ctx.mouse && s.mode !== "sleep" && ctx.now >= s.mouseCooldownUntil) {
    const cx = s.x + MASCOT_SIZE_PX * 0.5;
    const cy = s.y + MASCOT_SIZE_PX * 0.5;
    const dist = Math.hypot(ctx.mouse.x - cx, ctx.mouse.y - cy);
    if (dist < 32) {
      const away = cx >= ctx.mouse.x ? 1 : -1;
      const scurry = clampRailX(s.rail, s.x + away * randRange(36, 52));
      s.targetX =
        Math.abs(scurry - s.x) < 12 ? clampRailX(s.rail, s.x - away * 44) : scurry;
      s.speed = 58;
      s.mouseCooldownUntil = ctx.now + 5000;
      ctx.setDir(s.targetX >= s.x ? "right" : "left");
      ctx.setMode("walk");
    } else if (dist <= 64) {
      ctx.setDir(ctx.mouse.x >= cx ? "right" : "left");
      s.modeTimer = 1.4;
      s.mouseCooldownUntil = ctx.now + 5000;
      ctx.setMode("idle");
    }
  }

  if (ctx.isThinking && ctx.activeTab === "agent" && s.rail.id === "chat-divider") {
    const mid = clampRailX(s.rail, (s.rail.minX + s.rail.maxX - MASCOT_SIZE_PX) * 0.5);
    if (Math.abs(s.x - mid) > 14) {
      s.targetX = mid;
      s.speed = 32;
      ctx.setDir(mid >= s.x ? "right" : "left");
      ctx.setMode("walk");
    }
  }

  if (s.mode === "walk") {
    const diff = s.targetX - s.x;
    const step = s.speed * ctx.dt;
    if (Math.abs(diff) <= step) {
      s.x = s.targetX;
      s.modeTimer = randRange(3.5, 7.5);
      ctx.setMode("idle");
    } else {
      s.x += Math.sign(diff) * step;
      ctx.setDir(diff >= 0 ? "right" : "left");
    }
    ctx.paint(s.x, s.y);
    return;
  }

  if (s.mode === "idle") {
    s.modeTimer -= ctx.dt;
    if (s.modeTimer > 0) return;

    if (ctx.now >= s.nextHopAt && !ctx.isThinking) {
      const rails = collectVisibleMascotRails();
      const nextRail = rails.length >= 2 ? pickWeightedNextRail(rails, s.rail.id) : null;
      if (nextRail) {
        ctx.startHopTo(nextRail);
        return;
      }
      s.nextHopAt = ctx.now + randRange(35000, 65000);
    }

    const maxWalkX = Math.max(s.rail.minX, s.rail.maxX - MASCOT_SIZE_PX);
    const dest = randRange(s.rail.minX, maxWalkX);
    if (Math.abs(dest - s.x) > 18) {
      s.targetX = dest;
      s.speed = randRange(26, 36);
      ctx.setDir(dest >= s.x ? "right" : "left");
      ctx.setMode("walk");
    } else {
      if (Math.random() < 0.5) ctx.setDir(s.facing === "right" ? "left" : "right");
      s.modeTimer = randRange(3.5, 7.5);
    }
  }
}
