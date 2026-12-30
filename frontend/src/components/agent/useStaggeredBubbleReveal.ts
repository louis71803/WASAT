import { useEffect, useRef, useState } from "react";

const MAX_TOTAL_REVEAL_MS = 1200;

function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function useStaggeredBubbleReveal(
  bubbles: string[],
  isRevealing: boolean,
  onProgress?: () => void,
  onComplete?: () => void
): { visibleCount: number; isComplete: boolean } {
  const total = bubbles.length;
  const shouldAnimate = isRevealing && total > 1 && !prefersReducedMotion();
  const [visibleCount, setVisibleCount] = useState<number>(() => (shouldAnimate ? 1 : total));
  const progressRef = useRef(onProgress);
  const completeRef = useRef(onComplete);
  progressRef.current = onProgress;
  completeRef.current = onComplete;
  const lengthsKey = bubbles.map((b) => b.length).join(",");

  useEffect(() => {
    if (!shouldAnimate) {
      setVisibleCount(total);
      if (isRevealing) completeRef.current?.();
      return;
    }

    setVisibleCount(1);
    const lengths = lengthsKey ? lengthsKey.split(",").map(Number) : [];
    const rawDelays = lengths
      .slice(1)
      .map((len) => Math.min(420, Math.max(260, 240 + Math.round(len * 4))));
    const sum = rawDelays.reduce((acc, d) => acc + d, 0);
    const scale = sum > MAX_TOTAL_REVEAL_MS ? MAX_TOTAL_REVEAL_MS / sum : 1;

    const timers: number[] = [];
    let elapsed = 0;
    rawDelays.forEach((d, idx) => {
      elapsed += Math.round(d * scale);
      const nextVisible = idx + 2;
      const isLast = nextVisible === total;
      const tid = window.setTimeout(() => {
        setVisibleCount(nextVisible);
        progressRef.current?.();
        if (isLast) completeRef.current?.();
      }, elapsed);
      timers.push(tid);
    });

    return () => {
      for (const tid of timers) window.clearTimeout(tid);
    };
  }, [shouldAnimate, total, lengthsKey, isRevealing]);

  const effectiveCount = shouldAnimate ? Math.min(visibleCount, total) : total;
  return { visibleCount: effectiveCount, isComplete: effectiveCount >= total };
}
