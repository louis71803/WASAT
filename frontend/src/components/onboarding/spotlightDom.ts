export interface SpotlightBox {
  top: number;
  left: number;
  width: number;
  height: number;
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
): CardPositionStyle {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const width = Math.min(CARD_W, vw - CARD_PAD * 2);
  const clampX = (x: number) => Math.max(CARD_PAD, Math.min(x, vw - width - CARD_PAD));
  const clampY = (y: number) => Math.max(CARD_PAD, Math.min(y, vh - CARD_H - CARD_PAD));

  if (isTall) {
    return { left: clampX(Math.max(CARD_PAD, sidebarRight + 16)), bottom: 16 };
  }
  const boxBottom = box.top + box.height;
  const boxRight = box.left + box.width;
  if (vh - boxBottom - GAP >= CARD_H) {
    return { top: Math.max(CARD_PAD, boxBottom + GAP), left: clampX(box.left) };
  }
  if (box.top - GAP >= CARD_H) {
    return { top: Math.max(CARD_PAD, box.top - CARD_H - GAP), left: clampX(box.left) };
  }
  if (vw - boxRight - GAP >= width) {
    return { top: clampY(box.top), left: boxRight + GAP };
  }
  if (box.left - GAP >= width) {
    return { top: clampY(box.top), left: Math.max(CARD_PAD, box.left - width - GAP) };
  }
  return { left: clampX(Math.max(CARD_PAD, sidebarRight + 16)), bottom: 16 };
}
