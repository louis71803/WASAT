import React from "react";
import { createPortal } from "react-dom";
import type { NavTab } from "@/components/layout/Sidebar";
import { usePrefersReducedMotion } from "@/components/common/useAvatarMotion";
import { getMascotPalette, MASCOT_SIZE_PX } from "@/components/mascot/mascotPalettes";
import { MascotSpriteSvg } from "@/components/mascot/MascotSpriteSvg";
import { useMascotController } from "@/components/mascot/useMascotController";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";
import { resolveMascotPaletteKey, useMascotStore } from "@/stores/useMascotStore";
import { useOnboardingDemoStore } from "@/stores/useOnboardingDemoStore";
import { useOnboardingStore } from "@/stores/useOnboardingStore";

interface Props {
  activeTab: NavTab;
}

const MascotOverlayInner: React.FC<Props> = ({ activeTab }) => {
  const darkMode = useAppStore((s) => s.darkMode);
  const botName = useAppStore((s) => s.botName);
  const activePackId = useAvatarStore((s) => s.activePack?.id ?? s.selectedPackId);
  const chatStageExpanded = useAvatarStore((s) => s.chatStageExpanded);
  const stageDockedAt = useAvatarStore((s) => s.stageDockedAt);
  const isAgentThinking = useAvatarStore((s) => s.isAgentThinking);
  const colorMode = useMascotStore((s) => s.colorMode);
  const celebrationSeq = useMascotStore((s) => s.celebrationSeq);
  const demoActive = useOnboardingDemoStore((s) => s.active);
  const demoAct = useOnboardingDemoStore((s) => s.act);
  const demoTarget = useOnboardingDemoStore((s) => s.highlightTarget);
  const demoSecTarget = useOnboardingDemoStore((s) => s.secondaryHighlightTarget);
  const tourActive = useOnboardingStore((s) => s.active);
  const tourDismissed = useOnboardingStore((s) => s.dismissedAll);
  const tourCompletedPage = useOnboardingStore((s) => Boolean(s.completedPages[activeTab]));
  const tourStepIndex = useOnboardingStore((s) => s.currentStepIndex);
  const guideElevated = demoActive || (tourActive && !tourDismissed && !tourCompletedPage);
  const reducedMotion = usePrefersReducedMotion();

  const paletteKey = resolveMascotPaletteKey(colorMode, activePackId, botName);
  const palette = getMascotPalette(darkMode, paletteKey);

  const { actorRef, visible, visualState, facing, isBlinking, reactBurstKey, poke } =
    useMascotController({
      enabled: true,
      activeTab,
      reducedMotion,
      isAgentThinking,
      celebrationSeq,
      layoutHint: `${chatStageExpanded}-${stageDockedAt}-${activePackId}-${demoActive}-${demoAct}-${demoTarget}-${demoSecTarget}-${guideElevated}-${tourStepIndex}`,
    });

  const overlayNode = (
    <div
      data-spotlight-portal={guideElevated ? "true" : undefined}
      aria-hidden="false"
      className={`fixed inset-0 pointer-events-none overflow-hidden ${
        guideElevated ? "z-[48]" : "z-[32]"
      }`}
    >
      <button
        ref={actorRef}
        type="button"
        onClick={poke}
        aria-label="輕點與邊框小精靈互動"
        title="點我一下 ✦"
        style={{
          left: 0,
          top: 0,
          width: MASCOT_SIZE_PX,
          height: MASCOT_SIZE_PX,
          opacity: visible ? 1 : 0,
        }}
        className="fixed pointer-events-auto cursor-pointer select-none focus:outline-none p-0 m-0 border-0 bg-transparent transition-opacity duration-300"
      >
        <MascotSpriteSvg
          state={visualState}
          facing={facing}
          isBlinking={isBlinking}
          palette={palette}
          size={MASCOT_SIZE_PX}
          reactBurstKey={reactBurstKey}
        />
      </button>
    </div>
  );

  if (guideElevated && typeof document !== "undefined") {
    return createPortal(overlayNode, document.body);
  }
  return overlayNode;
};

export const MascotOverlay: React.FC<Props> = ({ activeTab }) => {
  const enabled = useMascotStore((s) => s.enabled);
  if (!enabled) return null;
  return <MascotOverlayInner activeTab={activeTab} />;
};
