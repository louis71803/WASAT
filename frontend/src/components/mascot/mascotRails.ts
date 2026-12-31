import type { NavTab } from "@/components/layout/Sidebar";
import { MASCOT_FOOT_INSET_RATIO, MASCOT_SIZE_PX } from "@/components/mascot/mascotPalettes";

export interface MascotRail {
  id: string;
  element: HTMLElement | null;
  minX: number;
  maxX: number;
  y: number;
  weight: number;
}

const RAIL_WEIGHTS: Readonly<Record<string, number>> = {
  "demo-card": 100,
  "tour-card": 100,
  "chat-divider": 75,
  "chat-top": 25,
  "dashboard-finance": 48,
  "dashboard-cubic": 36,
  "habits-heatmap": 65,
  "timeline-pomo": 65,
};

const CARD_CORNER_INSET = 18;
const MIN_RAIL_WIDTH = 96;
const MIN_TOP_CLEARANCE = MASCOT_SIZE_PX + 8;

function getSidebarRightEdge(): number {
  const aside = document.querySelector<HTMLElement>("aside");
  if (!aside) return 0;
  const rect = aside.getBoundingClientRect();
  return rect.width > 0 ? Math.round(rect.right) : 0;
}

function getFloatingAvatarRect(): DOMRect | null {
  const anchor =
    document.querySelector<HTMLElement>('[data-avatar-anchor="diary-stage"]') ??
    document.querySelector<HTMLElement>('[data-avatar-anchor="chat-stage"]');
  if (!anchor) return null;
  const rect = anchor.getBoundingClientRect();
  if (rect.width < 40 || rect.height < 40) return null;
  return rect;
}

export function railFootTopY(railY: number): number {
  return Math.round(railY - MASCOT_SIZE_PX + MASCOT_SIZE_PX * MASCOT_FOOT_INSET_RATIO);
}

export function clampRailX(rail: MascotRail, x: number): number {
  const upper = Math.max(rail.minX, rail.maxX - MASCOT_SIZE_PX);
  return Math.max(rail.minX, Math.min(upper, x));
}

export function collectVisibleMascotRails(): MascotRail[] {
  if (typeof window === "undefined") return [];
  const vw = window.innerWidth;
  const vh = window.innerHeight;

  const guideCardEl =
    document.querySelector<HTMLElement>('[data-mascot-rail="demo-card"]') ??
    document.querySelector<HTMLElement>('[data-mascot-rail="tour-card"]');
  if (guideCardEl) {
    const railId = guideCardEl.dataset.mascotRail || "demo-card";
    const r = guideCardEl.getBoundingClientRect();
    const rawX = Number(guideCardEl.dataset.demoTargetX);
    const rawY = Number(guideCardEl.dataset.demoTargetY);
    const left = Number.isFinite(rawX) ? rawX : r.left;
    const top = Number.isFinite(rawY) ? rawY : r.top;
    const width = r.width > 0 ? r.width : 344;
    if (width >= MIN_RAIL_WIDTH && top >= MASCOT_SIZE_PX - 12) {
      const minX = Math.max(8, Math.round(left + CARD_CORNER_INSET));
      const maxX = Math.min(vw - 8, Math.round(left + width - CARD_CORNER_INSET));
      if (maxX - minX >= MIN_RAIL_WIDTH) {
        return [{ id: railId, element: guideCardEl, minX, maxX, y: Math.round(top), weight: 100 }];
      }
    }
  }

  const sidebarRight = getSidebarRightEdge();
  const avatarRect = getFloatingAvatarRect();
  const rails: MascotRail[] = [];

  const nodes = document.querySelectorAll<HTMLElement>("[data-mascot-rail]");
  nodes.forEach((el) => {
    const id = el.dataset.mascotRail?.trim();
    if (!id) return;
    const rect = el.getBoundingClientRect();
    if (rect.width < MIN_RAIL_WIDTH || rect.height <= 0) return;

    const y = Math.round(rect.top);
    if (y < MIN_TOP_CLEARANCE || y > vh - 4) return;

    let minX = Math.max(sidebarRight + 12, Math.round(rect.left + CARD_CORNER_INSET));
    const maxX = Math.min(vw - 20, Math.round(rect.right - CARD_CORNER_INSET));

    if (avatarRect) {
      const spriteTop = y - MASCOT_SIZE_PX;
      const overlapsY = spriteTop <= avatarRect.bottom + 8 && y >= avatarRect.top - 8;
      if (overlapsY && avatarRect.right > minX) {
        minX = Math.max(minX, Math.round(avatarRect.right + 16));
      }
    }

    if (maxX - minX < MIN_RAIL_WIDTH) return;
    rails.push({
      id,
      element: el,
      minX,
      maxX,
      y,
      weight: RAIL_WEIGHTS[id] ?? 25,
    });
  });

  const bottomMinX = Math.max(88, sidebarRight + 16);
  const bottomMaxX = vw - 28;
  if (bottomMaxX - bottomMinX >= MIN_RAIL_WIDTH) {
    rails.push({
      id: "window-bottom",
      element: null,
      minX: bottomMinX,
      maxX: bottomMaxX,
      y: vh - 2,
      weight: rails.length > 0 ? 14 : 100,
    });
  }

  return rails;
}

export function pickPreferredRail(rails: MascotRail[], activeTab: NavTab): MascotRail | null {
  if (rails.length === 0) return null;
  const guideRail = rails.find((r) => r.id === "demo-card" || r.id === "tour-card");
  if (guideRail) return guideRail;
  const preferredOrder: Record<NavTab, readonly string[]> = {
    agent: ["chat-divider", "chat-top", "window-bottom"],
    dashboard: ["dashboard-finance", "dashboard-cubic", "window-bottom"],
    habits: ["habits-heatmap", "window-bottom"],
    timeline: ["timeline-pomo", "window-bottom"],
    settings: ["window-bottom"],
  };
  for (const id of preferredOrder[activeTab]) {
    const found = rails.find((r) => r.id === id);
    if (found) return found;
  }
  return rails[0];
}

export function pickWeightedNextRail(
  rails: MascotRail[],
  currentRailId: string
): MascotRail | null {
  const candidates = rails.filter((r) => r.id !== currentRailId);
  if (candidates.length === 0) return null;
  const total = candidates.reduce((acc, r) => acc + r.weight, 0);
  if (total <= 0) return candidates[0];
  let roll = Math.random() * total;
  for (const rail of candidates) {
    roll -= rail.weight;
    if (roll <= 0) return rail;
  }
  return candidates[candidates.length - 1];
}

export function findFreshRail(rails: MascotRail[], id: string): MascotRail | null {
  return rails.find((r) => r.id === id) ?? null;
}
