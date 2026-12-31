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
  stepKey: string;
  lockScroll?: boolean;
  onTargetMissing?: () => void;
}

export interface SpotlightGeometryResult {
  box: SpotlightBox | null;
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
  stepKey,
  lockScroll = true,
  onTargetMissing,
}: UseSpotlightGeometryArgs): SpotlightGeometryResult {
  const [box, setBox] = useState<SpotlightBox | null>(null);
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
        return null;
      }
      const el = document.querySelector<HTMLElement>(`[data-tour-id="${targetId}"]`);
      if (!el) {
        targetElRef.current = null;
        setBox(null);
        return null;
      }
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) {
        targetElRef.current = null;
        setBox(null);
        return null;
      }
      targetElRef.current = el;
      const vh = window.innerHeight;
      const tall = rect.height > vh - TALL_MARGIN_PX;
      setIsTall(tall);
      setSidebarRight(measureSidebarRight());

      if (allowScroll && scrolledKeyRef.current !== stepKey) {
        scrolledKeyRef.current = stepKey;
        scrollSettledAtRef.current = Date.now() + 420;
        if (tall) {
          window.scrollTo({ top: Math.max(0, window.scrollY + rect.top - 24), behavior: "smooth" });
        } else if (rect.top < 24 || rect.bottom > vh - 24) {
          el.scrollIntoView({ behavior: "smooth", block: "center" });
        }
      }

      setBox({
        top: rect.top - RING_PAD,
        left: rect.left - RING_PAD,
        width: rect.width + RING_PAD * 2,
        height: rect.height + RING_PAD * 2,
      });
      return el;
    },
    [enabled, targetId, stepKey]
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

  return { box, isTall, hasBlockingModal, sidebarRight, isStepTransition };
}
