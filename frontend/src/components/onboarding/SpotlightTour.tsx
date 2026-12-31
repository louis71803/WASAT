import React, { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ArrowLeft, ArrowRight, Check, Compass, X } from "lucide-react";
import type { NavTab } from "@/components/layout/Sidebar";
import { TOUR_STEPS_BY_PAGE } from "@/components/onboarding/tourSteps";
import { useOnboardingStore } from "@/stores/useOnboardingStore";

interface Props {
  activeTab: NavTab;
  onNavigateTab: (tab: NavTab) => void;
}

interface HighlightBox {
  top: number;
  left: number;
  width: number;
  height: number;
}

const CARD_WIDTH = 328;
const CARD_HEIGHT = 186;
const PAD = 12;
const RING_PAD = 4;

function computeCardPos(rect: HighlightBox): { top: number; left: number } {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const width = Math.min(CARD_WIDTH, vw - PAD * 2);
  const clampX = (x: number) => Math.max(PAD, Math.min(x, vw - width - PAD));
  if (vh - (rect.top + rect.height) - PAD >= CARD_HEIGHT) {
    return { top: rect.top + rect.height + PAD, left: clampX(rect.left) };
  }
  if (rect.top - PAD >= CARD_HEIGHT) {
    return { top: Math.max(PAD, rect.top - CARD_HEIGHT - PAD), left: clampX(rect.left) };
  }
  return { top: Math.max(PAD, vh - CARD_HEIGHT - 16), left: clampX(vw - width - 16) };
}

export const SpotlightTour: React.FC<Props> = ({ activeTab, onNavigateTab }) => {
  const {
    active,
    dismissedAll,
    completedPages,
    currentStepIndex,
    syncPage,
    nextStep,
    prevStep,
    skipCurrentPage,
    dismissAll,
  } = useOnboardingStore();

  const [box, setBox] = useState<HighlightBox | null>(null);
  const scrolledKeyRef = useRef("");

  useEffect(() => {
    syncPage(activeTab);
  }, [activeTab, syncPage]);

  const steps = TOUR_STEPS_BY_PAGE[activeTab] ?? [];
  const shouldShow = active && !dismissedAll && !completedPages[activeTab] && steps.length > 0;
  const safeIndex = Math.min(currentStepIndex, Math.max(0, steps.length - 1));
  const step = shouldShow ? steps[safeIndex] : null;

  const measureTarget = useCallback(
    (allowScroll: boolean): boolean => {
      if (!step) {
        setBox(null);
        return false;
      }
      const el = document.querySelector<HTMLElement>(`[data-tour-id="${step.target}"]`);
      if (!el) {
        setBox(null);
        return false;
      }
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) {
        setBox(null);
        return false;
      }
      const stepKey = `${activeTab}:${safeIndex}:${step.target}`;
      if (allowScroll && scrolledKeyRef.current !== stepKey) {
        scrolledKeyRef.current = stepKey;
        if (rect.top < 20 || rect.bottom > window.innerHeight - 20) {
          el.scrollIntoView({ behavior: "smooth", block: "center" });
        }
      }
      const top = Math.max(4, rect.top - RING_PAD);
      const bottom = Math.min(window.innerHeight - 4, rect.bottom + RING_PAD);
      setBox({
        top,
        left: Math.max(4, rect.left - RING_PAD),
        width: Math.min(window.innerWidth - 8, rect.width + RING_PAD * 2),
        height: Math.max(24, bottom - top),
      });
      return true;
    },
    [step, activeTab, safeIndex]
  );

  useEffect(() => {
    if (!shouldShow || !step) {
      setBox(null);
      return;
    }
    const foundNow = measureTarget(true);
    const t1 = window.setTimeout(() => {
      if (!measureTarget(false) && !foundNow) nextStep(steps.length, activeTab);
    }, 220);
    const t2 = window.setTimeout(() => {
      measureTarget(false);
    }, 380);

    let rafId = 0;
    const onViewportChange = () => {
      if (rafId) return;
      rafId = window.requestAnimationFrame(() => {
        rafId = 0;
        measureTarget(false);
      });
    };
    window.addEventListener("resize", onViewportChange, { passive: true });
    window.addEventListener("scroll", onViewportChange, { passive: true, capture: true });
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", onViewportChange);
      window.removeEventListener("scroll", onViewportChange, true);
    };
  }, [shouldShow, step, measureTarget, nextStep, steps.length, activeTab]);

  if (!shouldShow || !step || !box) return null;

  const cardPos = computeCardPos(box);
  const isLast = safeIndex >= steps.length - 1;

  return createPortal(
    <>
      <div
        aria-hidden="true"
        style={{ top: `${box.top}px`, left: `${box.left}px`, width: `${box.width}px`, height: `${box.height}px` }}
        className="fixed z-[76] pointer-events-none rounded-2xl ring-2 ring-[#D97757] dark:ring-[#E88D6D] shadow-[0_0_0_4px_rgba(217,119,87,0.16)] transition-all duration-300"
      />
      <div
        role="dialog"
        aria-label={`新手引導：${step.title}`}
        style={{ top: `${cardPos.top}px`, left: `${cardPos.left}px` }}
        className="fixed z-[77] w-[328px] max-w-[calc(100vw-24px)] rounded-2xl bg-[#FFFDF9]/[0.88] backdrop-blur-xl border border-[#D97757]/45 shadow-[0_18px_40px_-10px_rgba(44,38,33,0.22)] dark:bg-[#231F1C]/[0.90] dark:border-[#E88D6D]/45 dark:shadow-[0_18px_40px_-10px_rgba(0,0,0,0.55)] p-4 text-[var(--wasat-text)] transition-all duration-300"
      >
        <div className="flex items-center justify-between gap-2 mb-2">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]">
            <Compass className="w-3 h-3" />
            <span>步驟 {safeIndex + 1} / {steps.length}</span>
          </span>
          <button type="button" onClick={dismissAll} title="全部略過，不再顯示新手引導" aria-label="全部略過" className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)] transition-colors">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
        <h3 className="text-xs font-extrabold leading-snug mb-1">{step.title}</h3>
        <p className="text-[11px] leading-relaxed text-[var(--wasat-text-muted)]">{step.description}</p>
        {step.actionButton && (
          <div className="mt-2.5">
            <button
              type="button"
              onClick={() => {
                skipCurrentPage(activeTab);
                onNavigateTab(step.actionButton!.targetTab);
              }}
              className="px-3 py-1.5 rounded-xl bg-[var(--wasat-accent-soft)] hover:bg-[#D97757]/20 text-[#C46344] dark:text-[#E88D6D] text-[11px] font-bold transition-colors"
            >
              {step.actionButton.label}
            </button>
          </div>
        )}
        <div className="mt-3.5 pt-2.5 border-t border-dashed border-[var(--wasat-border)] flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 text-[11px] font-semibold text-[var(--wasat-text-muted)]">
            <button type="button" onClick={() => skipCurrentPage(activeTab)} className="hover:text-[var(--wasat-text)] transition-colors">略過</button>
            <button type="button" onClick={dismissAll} className="hover:text-[var(--wasat-text)] transition-colors">不再顯示</button>
          </div>
          <div className="flex items-center gap-1.5">
            {safeIndex > 0 && (
              <button type="button" onClick={prevStep} aria-label="上一步" className="p-1.5 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)] transition-colors">
                <ArrowLeft className="w-3.5 h-3.5" />
              </button>
            )}
            <button
              type="button"
              onClick={() => nextStep(steps.length, activeTab)}
              className="px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-[11px] font-bold inline-flex items-center gap-1 shadow-sm transition-colors"
            >
              <span>{isLast ? "完成" : "下一步"}</span>
              {isLast ? <Check className="w-3.5 h-3.5" /> : <ArrowRight className="w-3.5 h-3.5" />}
            </button>
          </div>
        </div>
      </div>
    </>,
    document.body
  );
};
