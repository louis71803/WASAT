export interface SpotlightBox {
  top: number;
  left: number;
  width: number;
  height: number;
  radius: number;
}

export function buildSpotlightMaskUrl(
  vw: number,
  vh: number,
  boxes: readonly SpotlightBox[]
): string {
  const holes = boxes
    .map((b) => {
      const r = Math.min(b.radius, b.width / 2, b.height / 2);
      return `<rect x='${b.left.toFixed(1)}' y='${b.top.toFixed(1)}' width='${b.width.toFixed(
        1
      )}' height='${b.height.toFixed(1)}' rx='${r.toFixed(1)}' ry='${r.toFixed(1)}' fill='black'/>`;
    })
    .join("");
  const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='${vw}' height='${vh}' viewBox='0 0 ${vw} ${vh}'><defs><mask id='m'><rect width='100%' height='100%' fill='white'/>${holes}</mask></defs><rect width='100%' height='100%' fill='white' mask='url(#m)'/></svg>`;
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
}

export interface CardPositionStyle {
  top?: number;
  bottom?: number;
  left: number;
}

const CARD_W = 344;
const CARD_H = 212;
const GAP = 14;
export const CARD_PAD = 14;

export function detectBlockingModal(): boolean {
  if (typeof document === "undefined") return false;
  for (const child of Array.from(document.body.children)) {
    if (!(child instanceof HTMLElement)) continue;
    if (child.getAttribute("data-spotlight-portal") === "true") continue;
    const isAriaModal = child.getAttribute("aria-modal") === "true";
    const isFixedBackdrop =
      child.classList.contains("fixed") && child.classList.contains("inset-0");
    if (isAriaModal || isFixedBackdrop) return true;
  }
  return false;
}

export function measureSidebarRight(): number {
  const aside = document.querySelector<HTMLElement>('aside[aria-label="主導覽側邊欄"]');
  if (!aside) return 72;
  const r = aside.getBoundingClientRect();
  return r.width > 0 ? Math.round(r.right) : 72;
}

export function canScrollInsideTarget(
  eventTarget: EventTarget | null,
  boundaryEl: HTMLElement | null,
  deltaY: number
): boolean {
  if (!(eventTarget instanceof HTMLElement) || !boundaryEl || !boundaryEl.contains(eventTarget)) {
    return false;
  }
  let cur: HTMLElement | null = eventTarget;
  while (cur && boundaryEl.contains(cur)) {
    const overflowY = window.getComputedStyle(cur).overflowY;
    if ((overflowY === "auto" || overflowY === "scroll") && cur.scrollHeight > cur.clientHeight + 2) {
      if (deltaY === 0) return true;
      if (deltaY < 0 && cur.scrollTop > 0) return true;
      if (deltaY > 0 && cur.scrollTop + cur.clientHeight < cur.scrollHeight - 1) return true;
    }
    if (cur === boundaryEl) break;
    cur = cur.parentElement;
  }
  return false;
}

export function computeCardStyle(
  box: SpotlightBox,
  isTall: boolean,
  sidebarRight: number
): { top: number; left: number } {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const width = Math.min(CARD_W, vw - CARD_PAD * 2);
  const clampX = (x: number) => Math.max(CARD_PAD, Math.min(x, vw - width - CARD_PAD));
  const clampY = (y: number) => Math.max(CARD_PAD, Math.min(y, vh - CARD_H - CARD_PAD));
  const bottomDockedY = Math.max(CARD_PAD, vh - CARD_H - 18);

  const boxBottom = box.top + box.height;
  const boxRight = box.left + box.width;
  const boxCenterY = box.top + box.height / 2;
  const centeredY = clampY(boxCenterY - CARD_H / 2);

  if (isTall) {
    // Right-side tall column (e.g. agent-right-panel): hug directly left, vertically centered
    if (box.left > vw * 0.45 && box.left - GAP >= width) {
      return { top: centeredY, left: Math.max(CARD_PAD, box.left - width - GAP) };
    }
    // Left-side tall column (e.g. agent-left-sidebar) or center pane with right room
    if (vw - boxRight - GAP >= width) {
      return { top: centeredY, left: boxRight + GAP };
    }
    if (box.left - GAP >= width) {
      return { top: centeredY, left: Math.max(CARD_PAD, box.left - width - GAP) };
    }
    // Full-width tall panel (e.g. Settings accordions): bottom-left to avoid bottom-right Save buttons
    return { top: bottomDockedY, left: clampX(Math.max(CARD_PAD, sidebarRight + 16)) };
  }
  if (vh - boxBottom - GAP >= CARD_H) {
    return { top: Math.max(CARD_PAD, boxBottom + GAP), left: clampX(box.left) };
  }
  if (box.top - GAP >= CARD_H) {
    return { top: Math.max(CARD_PAD, box.top - CARD_H - GAP), left: clampX(box.left) };
  }
  if (vw - boxRight - GAP >= width) {
    return { top: centeredY, left: boxRight + GAP };
  }
  if (box.left - GAP >= width) {
    return { top: centeredY, left: Math.max(CARD_PAD, box.left - width - GAP) };
  }
  return { top: bottomDockedY, left: clampX(Math.max(CARD_PAD, sidebarRight + 16)) };
}

const DEMO_W = 352;
const DEMO_H = 148;

export function computeDemoCardStyle(
  box: SpotlightBox | null,
  isTall: boolean,
  sidebarRight: number
): { top: number; left: number } {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const width = Math.min(DEMO_W, vw - CARD_PAD * 2);
  const clampX = (x: number) => Math.max(CARD_PAD, Math.min(x, vw - width - CARD_PAD));
  const clampY = (y: number) => Math.max(CARD_PAD, Math.min(y, vh - DEMO_H - CARD_PAD));
  const bottomDockedY = Math.max(CARD_PAD, vh - DEMO_H - 18);

  if (!box) {
    return { top: 24, left: clampX((vw - width) / 2) };
  }

  const boxCenterX = box.left + box.width / 2;
  const boxCenterY = box.top + box.height / 2;
  const boxRight = box.left + box.width;
  const boxBottom = box.top + box.height;
  const centeredX = clampX(boxCenterX - width / 2);
  const centeredY = clampY(boxCenterY - DEMO_H / 2);

  // Narrow left-side anchor (e.g. bottom-left avatar dock): hug right side aligned with vertical center
  if (box.width <= 260 && vw - boxRight - GAP >= width) {
    return { top: centeredY, left: boxRight + GAP };
  }
  // Right-column anchor (e.g. Pomodoro controller): hug left side aligned with vertical center
  if (box.left > vw * 0.45 && box.left - GAP >= width) {
    return { top: centeredY, left: Math.max(CARD_PAD, box.left - width - GAP) };
  }
  // Tall center workspace (e.g. Agent chat main stage): prefer beside right or left edge at vertical center
  if (isTall) {
    if (vw - boxRight - GAP >= width) return { top: centeredY, left: boxRight + GAP };
    if (box.left - GAP >= width) return { top: centeredY, left: Math.max(CARD_PAD, box.left - width - GAP) };
    return { top: bottomDockedY, left: clampX(Math.max(CARD_PAD, sidebarRight + 16)) };
  }
  // Lower-half box (e.g. chat input at bottom): hug directly above, centered on the bright box
  if (boxCenterY >= vh * 0.48 && box.top - GAP >= DEMO_H) {
    return { top: Math.max(CARD_PAD, box.top - DEMO_H - GAP), left: centeredX };
  }
  // Upper-half box (e.g. KPIs or heatmap): hug directly below, centered on the bright box
  if (vh - boxBottom - GAP >= DEMO_H) {
    return { top: Math.max(CARD_PAD, boxBottom + GAP), left: centeredX };
  }
  if (box.top - GAP >= DEMO_H) {
    return { top: Math.max(CARD_PAD, box.top - DEMO_H - GAP), left: centeredX };
  }
  if (vw - boxRight - GAP >= width) return { top: centeredY, left: boxRight + GAP };
  if (box.left - GAP >= width) return { top: centeredY, left: Math.max(CARD_PAD, box.left - width - GAP) };
  return { top: bottomDockedY, left: clampX(Math.max(CARD_PAD, sidebarRight + 16)) };
}
