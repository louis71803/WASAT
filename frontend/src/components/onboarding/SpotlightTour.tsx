import React, { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import type { NavTab } from "@/components/layout/Sidebar";
import { SpotlightCard } from "@/components/onboarding/SpotlightCard";
import { TOUR_STEPS_BY_PAGE } from "@/components/onboarding/tourSteps";
import { useSpotlightGeometry } from "@/components/onboarding/useSpotlightGeometry";
import { useAppStore } from "@/stores/useAppStore";
import { getNextIncompletePage, useOnboardingStore } from "@/stores/useOnboardingStore";
import "@/styles/onboarding.css";

interface Props {
  activeTab: NavTab;
  onNavigateTab: (tab: NavTab) => void;
  demoActive?: boolean;
  demoHighlightTarget?: string | null;
  onStartDemo?: () => void;
}

export const SpotlightTour: React.FC<Props> = ({
  activeTab,
  onNavigateTab,
  demoActive = false,
  demoHighlightTarget = null,
  onStartDemo,
}) => {
  const {
    active,
    dismissedAll,
    completedPages,
    currentStepIndex,
    syncPage,
    jumpToStep,
    nextStep,
    prevStep,
    completeCurrentPage,
    dismissAll,
  } = useOnboardingStore();
  const featureHabitsEnabled = useAppStore((s) => s.featureHabitsEnabled);
  const [pausedMissingPage, setPausedMissingPage] = useState<string | null>(null);

  useEffect(() => {
    syncPage(activeTab);
    setPausedMissingPage(null);
  }, [activeTab, syncPage]);

  const steps = TOUR_STEPS_BY_PAGE[activeTab] ?? [];
  const regularTourActive =
    !demoActive && active && !dismissedAll && !completedPages[activeTab] && steps.length > 0;
  const safeIndex = Math.min(currentStepIndex, Math.max(0, steps.length - 1));
  const step = regularTourActive && pausedMissingPage !== activeTab ? steps[safeIndex] : null;

  const targetId = demoActive ? demoHighlightTarget : (step?.target ?? null);
  const stepKey = demoActive
    ? `demo:${activeTab}:${demoHighlightTarget ?? "none"}`
    : `${activeTab}:${safeIndex}:${step?.target ?? "none"}`;

  const handleTargetMissing = useCallback(() => {
    if (demoActive || !regularTourActive) return;
    for (let idx = safeIndex + 1; idx < steps.length; idx += 1) {
      const candidate = document.querySelector<HTMLElement>(`[data-tour-id="${steps[idx].target}"]`);
      if (candidate) {
        const r = candidate.getBoundingClientRect();
        if (r.width > 0 && r.height > 0) {
          jumpToStep(idx);
          return;
        }
      }
    }
    setPausedMissingPage(activeTab);
  }, [demoActive, regularTourActive, safeIndex, steps, jumpToStep, activeTab]);

  const { box, isTall, hasBlockingModal, sidebarRight, isStepTransition } = useSpotlightGeometry({
    enabled: Boolean(targetId),
    targetId,
    stepKey,
    lockScroll: !demoActive,
    onTargetMissing: handleTargetMissing,
  });

  if (typeof document === "undefined" || !targetId || !box) return null;

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const topH = Math.max(0, Math.min(vh, box.top));
  const bottomTop = Math.max(0, Math.min(vh, box.top + box.height));
  const bottomH = Math.max(0, vh - bottomTop);
  const midH = Math.max(0, bottomTop - topH);
  const leftW = Math.max(0, Math.min(vw, box.left));
  const rightLeft = Math.max(0, Math.min(vw, box.left + box.width));
  const rightW = Math.max(0, vw - rightLeft);

  const maskTransition = isStepTransition ? "transition-all duration-200 ease-out" : "";
  const maskBase = `fixed z-[44] bg-[#151311]/[0.46] dark:bg-black/[0.62] backdrop-blur-[2px] ${
    hasBlockingModal ? "opacity-0 pointer-events-none" : "opacity-100 pointer-events-auto"
  } ${maskTransition}`;

  const nextIncompletePage = getNextIncompletePage(activeTab, completedPages, featureHabitsEnabled);

  return createPortal(
    <>
      <div
        data-spotlight-portal="true"
        aria-hidden="true"
        style={{ top: 0, left: 0, width: "100vw", height: `${topH}px` }}
        className={maskBase}
      />
      <div
        data-spotlight-portal="true"
        aria-hidden="true"
        style={{ top: `${bottomTop}px`, left: 0, width: "100vw", height: `${bottomH}px` }}
        className={maskBase}
      />
      <div
        data-spotlight-portal="true"
        aria-hidden="true"
        style={{ top: `${topH}px`, left: 0, width: `${leftW}px`, height: `${midH}px` }}
        className={maskBase}
      />
      <div
        data-spotlight-portal="true"
        aria-hidden="true"
        style={{ top: `${topH}px`, left: `${rightLeft}px`, width: `${rightW}px`, height: `${midH}px` }}
        className={maskBase}
      />

      <div
        data-spotlight-portal="true"
        aria-hidden="true"
        style={{
          top: `${box.top}px`,
          left: `${box.left}px`,
          width: `${box.width}px`,
          height: `${box.height}px`,
        }}
        className={`fixed z-[45] pointer-events-none rounded-2xl ring-2 ring-[#D97757] dark:ring-[#E88D6D] wasat-spotlight-ring ${
          hasBlockingModal ? "opacity-0" : "opacity-100"
        } ${isStepTransition ? "transition-[top,left,width,height] duration-200 ease-out" : ""}`}
      />

      {!demoActive && step && !hasBlockingModal && (
        <SpotlightCard
          step={step}
          stepIndex={safeIndex}
          totalSteps={steps.length}
          box={box}
          isTall={isTall}
          sidebarRight={sidebarRight}
          isStepTransition={isStepTransition}
          nextIncompletePage={nextIncompletePage}
          onPrev={prevStep}
          onNext={() => nextStep(steps.length, activeTab)}
          onCompletePage={() => completeCurrentPage(activeTab)}
          onDismissAll={dismissAll}
          onNavigateTab={onNavigateTab}
          onStartDemo={onStartDemo}
        />
      )}
    </>,
    document.body
  );
};
