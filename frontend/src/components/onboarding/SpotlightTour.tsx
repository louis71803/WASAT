import React, { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { NavTab } from "@/components/layout/Sidebar";
import { DemoControlBar } from "@/components/onboarding/DemoControlBar";
import { SpotlightCard } from "@/components/onboarding/SpotlightCard";
import { buildSpotlightMaskUrl } from "@/components/onboarding/spotlightDom";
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
  demoSecondaryTarget?: string | null;
  onStartDemo?: () => void;
  onNextDemoAct?: () => void;
  onStopDemo?: (handoffToSettings: boolean) => void;
}

export const SpotlightTour: React.FC<Props> = ({
  activeTab,
  onNavigateTab,
  demoActive = false,
  demoHighlightTarget = null,
  demoSecondaryTarget = null,
  onStartDemo,
  onNextDemoAct,
  onStopDemo,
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
  const secondaryTargetId = demoActive ? demoSecondaryTarget : null;
  const stepKey = demoActive
    ? `demo:${activeTab}:${demoHighlightTarget ?? "none"}:${demoSecondaryTarget ?? "none"}`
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

  const { box, cardBox, secondaryBox, isTall, hasBlockingModal, sidebarRight, isStepTransition } =
    useSpotlightGeometry({
      enabled: Boolean(targetId),
      targetId,
      secondaryTargetId,
      stepKey,
      lockScroll: !demoActive,
      includeChatAvatar: demoActive && activeTab === "agent",
      onTargetMissing: handleTargetMissing,
    });

  const lastDemoBoxRef = useRef<typeof box>(null);
  if (demoActive && (cardBox ?? box)) {
    lastDemoBoxRef.current = cardBox ?? box;
  } else if (!demoActive) {
    lastDemoBoxRef.current = null;
  }
  const demoAnchorBox = cardBox ?? box ?? lastDemoBoxRef.current;

  if (typeof document === "undefined") return null;
  if (!demoActive && (!targetId || !box)) return null;

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const activeBoxes = [box, secondaryBox].filter((b): b is NonNullable<typeof b> => b !== null);
  const maskUrl = activeBoxes.length > 0 ? buildSpotlightMaskUrl(vw, vh, activeBoxes) : undefined;

  const topH = box ? Math.max(0, Math.min(vh, box.top)) : 0;
  const bottomTop = box ? Math.max(0, Math.min(vh, box.top + box.height)) : 0;
  const bottomH = box ? Math.max(0, vh - bottomTop) : 0;
  const midH = box ? Math.max(0, bottomTop - topH) : 0;
  const leftW = box ? Math.max(0, Math.min(vw, box.left)) : 0;
  const rightLeft = box ? Math.max(0, Math.min(vw, box.left + box.width)) : 0;
  const rightW = box ? Math.max(0, vw - rightLeft) : 0;

  const blockerCls = `fixed z-[44] bg-transparent ${
    hasBlockingModal ? "pointer-events-none" : "pointer-events-auto"
  }`;

  const nextIncompletePage = getNextIncompletePage(activeTab, completedPages, featureHabitsEnabled);

  return createPortal(
    <>
      {activeBoxes.length > 0 && maskUrl && (
        <>
          <div
            data-spotlight-portal="true"
            aria-hidden="true"
            style={{ maskImage: maskUrl, WebkitMaskImage: maskUrl }}
            className={`fixed inset-0 z-[44] pointer-events-none bg-[#151311]/[0.46] dark:bg-black/[0.62] backdrop-blur-[2px] transition-opacity duration-200 ${
              hasBlockingModal ? "opacity-0" : "opacity-100"
            }`}
          />

          {box && (
            <>
              <div data-spotlight-portal="true" aria-hidden="true" style={{ top: 0, left: 0, width: "100vw", height: `${topH}px` }} className={blockerCls} />
              <div data-spotlight-portal="true" aria-hidden="true" style={{ top: `${bottomTop}px`, left: 0, width: "100vw", height: `${bottomH}px` }} className={blockerCls} />
              <div data-spotlight-portal="true" aria-hidden="true" style={{ top: `${topH}px`, left: 0, width: `${leftW}px`, height: `${midH}px` }} className={blockerCls} />
              <div data-spotlight-portal="true" aria-hidden="true" style={{ top: `${topH}px`, left: `${rightLeft}px`, width: `${rightW}px`, height: `${midH}px` }} className={blockerCls} />
            </>
          )}

          {activeBoxes.map((b, idx) => (
            <div
              key={idx}
              data-spotlight-portal="true"
              aria-hidden="true"
              style={{
                top: `${b.top}px`,
                left: `${b.left}px`,
                width: `${b.width}px`,
                height: `${b.height}px`,
                borderRadius: `${b.radius}px`,
              }}
              className={`fixed z-[45] pointer-events-none box-border border-2 border-[#D97757] dark:border-[#E88D6D] wasat-spotlight-ring ${
                hasBlockingModal ? "opacity-0" : "opacity-100"
              }`}
            />
          ))}
        </>
      )}

      {demoActive && !hasBlockingModal && onNextDemoAct && onStopDemo && (
        <DemoControlBar
          box={demoAnchorBox}
          isTall={isTall}
          sidebarRight={sidebarRight}
          isStepTransition={isStepTransition}
          onNextAct={onNextDemoAct}
          onStopDemo={onStopDemo}
        />
      )}

      {!demoActive && step && box && !hasBlockingModal && (
        <SpotlightCard
          step={step}
          stepIndex={safeIndex}
          totalSteps={steps.length}
          box={cardBox ?? box}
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
