import { useCallback, useEffect, useRef, useState } from "react";
import {
  canScrollInsideTarget,
  detectBlockingModal,
  measureSidebarRight,
  type SpotlightBox,
} from "@/components/onboarding/spotlightDom";

export type { SpotlightBox };

interface UseSpotlightGeometryArgs {
  enabled: boolean;
  targetId: string | null;
  secondaryTargetId?: string | null;
  stepKey: string;
  lockScroll?: boolean;
  includeChatAvatar?: boolean;
  onTargetMissing?: () => void;
}

export interface SpotlightGeometryResult {
  box: SpotlightBox | null;
  cardBox: SpotlightBox | null;
  secondaryBox: SpotlightBox | null;
  isTall: boolean;
  hasBlockingModal: boolean;
  sidebarRight: number;
  isStepTransition: boolean;
}

const RING_PAD = 6;
const TALL_MARGIN_PX = 180;
const RETRY_INTERVAL_MS = 120;
const MAX_RETRIES = 16;

export function useSpotlightGeometry({
  enabled,
  targetId,
  secondaryTargetId = null,
  stepKey,
  lockScroll = true,
  includeChatAvatar = false,
  onTargetMissing,
}: UseSpotlightGeometryArgs): SpotlightGeometryResult {
  const [box, setBox] = useState<SpotlightBox | null>(null);
  const [cardBox, setCardBox] = useState<SpotlightBox | null>(null);
  const [secondaryBox, setSecondaryBox] = useState<SpotlightBox | null>(null);
  const [isTall, setIsTall] = useState(false);
  const [hasBlockingModal, setHasBlockingModal] = useState(false);
  const [sidebarRight, setSidebarRight] = useState(72);
  const [isStepTransition, setIsStepTransition] = useState(false);

  const targetElRef = useRef<HTMLElement | null>(null);
  const scrolledKeyRef = useRef("");
  const scrollSettledAtRef = useRef(0);
  const transitionTimerRef = useRef<number | null>(null);
  const onMissingRef = useRef(onTargetMissing);
  onMissingRef.current = onTargetMissing;

  const measure = useCallback(
    (allowScroll: boolean): HTMLElement | null => {
      if (!enabled || !targetId) {
        targetElRef.current = null;
        setBox(null);
        setCardBox(null);
        setSecondaryBox(null);
        return null;
      }
      const el = document.querySelector<HTMLElement>(`[data-tour-id="${targetId}"]`);
      if (!el) {
        targetElRef.current = null;
        setBox(null);
        setCardBox(null);
        setSecondaryBox(null);
        return null;
      }
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) {
        targetElRef.current = null;
        setBox(null);
        setCardBox(null);
        setSecondaryBox(null);
        return null;
      }
      targetElRef.current = el;
      const vh = window.innerHeight;
      const tall = rect.height > vh - TALL_MARGIN_PX;
      setIsTall(tall);
      setSidebarRight(measureSidebarRight());

      let scrollDeltaY = 0;
      if (allowScroll && scrolledKeyRef.current !== stepKey) {
        scrolledKeyRef.current = stepKey;
        const maxScrollY = Math.max(0, document.documentElement.scrollHeight - vh);
        let desiredScrollY = window.scrollY;
        if (tall) {
          desiredScrollY = Math.max(0, Math.min(maxScrollY, window.scrollY + rect.top - 24));
        } else if (rect.top < 24 || rect.bottom > vh - 24) {
          desiredScrollY = Math.max(
            0,
            Math.min(maxScrollY, window.scrollY + rect.top - (vh - rect.height) / 2)
          );
        }
        scrollDeltaY = desiredScrollY - window.scrollY;
        if (Math.abs(scrollDeltaY) >= 4) {
          scrollSettledAtRef.current = Date.now() + 480;
          window.scrollTo({ top: desiredScrollY, behavior: "smooth" });
        } else {
          scrollDeltaY = 0;
          scrollSettledAtRef.current = 0;
        }
      }

      let boxTop = rect.top - RING_PAD;
      let boxLeft = rect.left - RING_PAD;
      let boxRight = rect.right + RING_PAD;
      let boxBottom = rect.bottom + RING_PAD;

      if (includeChatAvatar) {
        const avatarEl = document.querySelector<HTMLElement>('[data-avatar-anchor="chat-stage"]');
        const avRect = avatarEl?.getBoundingClientRect();
        if (avRect && avRect.width > 0 && avRect.height > 0) {
          boxTop = Math.min(boxTop, avRect.top - 14);
          boxLeft = Math.min(boxLeft, avRect.left - 14);
          boxRight = Math.max(boxRight, avRect.right + 14);
          boxBottom = Math.max(boxBottom, avRect.bottom + 14);
        }
      } else if (targetId === "sidebar-avatar-dock") {
        boxTop = rect.top - 14;
        boxLeft = rect.left - 14;
        boxRight = rect.right + 14;
        boxBottom = rect.bottom + 14;
      }

      const isAvatarDock = targetId === "sidebar-avatar-dock";
      const liveBox: SpotlightBox = {
        top: boxTop,
        left: boxLeft,
        width: boxRight - boxLeft,
        height: boxBottom - boxTop,
        radius: isAvatarDock ? Math.round((boxRight - boxLeft) / 2) : 16,
      };
      setBox(liveBox);
      if (scrollDeltaY !== 0) {
        setCardBox({ ...liveBox, top: liveBox.top - scrollDeltaY });
      } else if (Date.now() >= scrollSettledAtRef.current) {
        setCardBox(liveBox);
      }

      if (secondaryTargetId) {
        const secEl = document.querySelector<HTMLElement>(`[data-tour-id="${secondaryTargetId}"]`);
        const secRect = secEl?.getBoundingClientRect();
        if (secRect && secRect.width > 0 && secRect.height > 0) {
          const pad = secondaryTargetId === "sidebar-avatar-dock" ? 12 : RING_PAD;
          const sw = secRect.width + pad * 2;
          const sh = secRect.height + pad * 2;
          setSecondaryBox({
            top: secRect.top - pad,
            left: secRect.left - pad,
            width: sw,
            height: sh,
            radius: secondaryTargetId === "sidebar-avatar-dock" ? Math.round(Math.min(sw, sh) / 2) : 16,
          });
        } else {
          setSecondaryBox(null);
        }
      } else {
        setSecondaryBox(null);
      }
      return el;
    },
    [enabled, targetId, secondaryTargetId, stepKey, includeChatAvatar]
  );

  useEffect(() => {
    if (!enabled) {
      setHasBlockingModal(false);
      return;
    }
    const syncModal = () => setHasBlockingModal(detectBlockingModal());
    syncModal();
    const mo = new MutationObserver(syncModal);
    mo.observe(document.body, { childList: true, subtree: false });
    return () => mo.disconnect();
  }, [enabled]);

  useEffect(() => {
    if (!enabled || !targetId) {
      setBox(null);
      setIsStepTransition(false);
      return;
    }
    setIsStepTransition(true);
    if (transitionTimerRef.current !== null) window.clearTimeout(transitionTimerRef.current);
    transitionTimerRef.current = window.setTimeout(() => {
      transitionTimerRef.current = null;
      setIsStepTransition(false);
    }, 200);

    let ro: ResizeObserver | null = null;
    let rafId = 0;
    let retries = 0;
    let retryTimer: number | null = null;

    const scheduleMeasure = (cancelTransition: boolean) => {
      if (cancelTransition) setIsStepTransition(false);
      if (rafId) return;
      rafId = window.requestAnimationFrame(() => {
        rafId = 0;
        measure(false);
      });
    };

    const attemptLocate = () => {
      const el = measure(true);
      if (el) {
        ro?.disconnect();
        ro = new ResizeObserver(() => scheduleMeasure(false));
        ro.observe(el);
        return;
      }
      retries += 1;
      if (retries <= MAX_RETRIES) retryTimer = window.setTimeout(attemptLocate, RETRY_INTERVAL_MS);
      else onMissingRef.current?.();
    };

    attemptLocate();
    const onScroll = () => scheduleMeasure(true);
    const onResize = () => scheduleMeasure(false);
    window.addEventListener("scroll", onScroll, { passive: true, capture: true });
    window.addEventListener("resize", onResize, { passive: true });
    return () => {
      if (retryTimer !== null) window.clearTimeout(retryTimer);
      if (transitionTimerRef.current !== null) window.clearTimeout(transitionTimerRef.current);
      if (rafId) window.cancelAnimationFrame(rafId);
      ro?.disconnect();
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", onResize);
    };
  }, [enabled, targetId, stepKey, measure]);

  useEffect(() => {
    if (!enabled || !lockScroll || hasBlockingModal || !box) return;

    const onWheel = (e: WheelEvent) => {
      const el = targetElRef.current;
      if (canScrollInsideTarget(e.target, el, e.deltaY)) return;
      if (!isTall) {
        if (Date.now() >= scrollSettledAtRef.current) e.preventDefault();
        return;
      }
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const docTop = window.scrollY + rect.top;
      const minY = Math.max(0, docTop - 32);
      const maxY = Math.max(minY, docTop + rect.height - window.innerHeight + 96);
      if ((e.deltaY < 0 && window.scrollY <= minY) || (e.deltaY > 0 && window.scrollY >= maxY)) {
        e.preventDefault();
      }
    };

    const onTouchMove = (e: TouchEvent) => {
      if (isTall) return;
      if (canScrollInsideTarget(e.target, targetElRef.current, 0)) return;
      if (Date.now() >= scrollSettledAtRef.current) e.preventDefault();
    };

    const onKeyDown = (e: KeyboardEvent) => {
      if (isTall) return;
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || (e.target as HTMLElement | null)?.isContentEditable) return;
      if (["PageUp", "PageDown", "Home", "End", " "].includes(e.key)) e.preventDefault();
    };

    window.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("touchmove", onTouchMove, { passive: false });
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("touchmove", onTouchMove);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [enabled, lockScroll, hasBlockingModal, box, isTall]);

  return { box, cardBox, secondaryBox, isTall, hasBlockingModal, sidebarRight, isStepTransition };
}
