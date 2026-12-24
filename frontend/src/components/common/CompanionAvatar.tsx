import React, { useEffect, useMemo, useRef, useState } from "react";
import { Sparkles } from "lucide-react";
import { resolveMoodVisual } from "@/api/avatarAssets";
import {
  useNaturalBlink,
  usePrefersReducedMotion,
  usePupilTracking,
} from "@/components/common/useAvatarMotion";
import { resolveEffectiveMood, useAvatarStore } from "@/stores/useAvatarStore";
import { useCubicStore } from "@/stores/useCubicStore";

export interface CompanionAvatarProps {
  size?: number;
  moodOverride?: string | null;
  enableEyeTracking?: boolean;
  enableBlink?: boolean;
  className?: string;
  alt?: string;
}

const LAYER_IMG_CLS =
  "absolute inset-0 w-full h-full object-cover select-none pointer-events-none";

function getBackdropToneClass(moodId: string): string {
  if (moodId === "focused" || moodId === "caring" || moodId.startsWith("break_")) {
    return "bg-gradient-to-br from-[#F4F6EE] via-[#E4EFE8] to-[#D4E6DC] dark:from-[#242B27] dark:via-[#202724] dark:to-[#191E1C]";
  }
  if (
    moodId === "happy" ||
    moodId === "happy_smile" ||
    moodId === "playful" ||
    moodId === "shy" ||
    moodId === "surprised"
  ) {
    return "bg-gradient-to-br from-[#FDF3EA] via-[#F7DFD1] to-[#EFCAB7] dark:from-[#342620] dark:via-[#2C211C] dark:to-[#221A17]";
  }
  return "bg-gradient-to-br from-[#FAF3E8] via-[#F2E6D6] to-[#E9D9C5] dark:from-[#2E2721] dark:via-[#26201C] dark:to-[#1E1A17]";
}

export const CompanionAvatar: React.FC<CompanionAvatarProps> = ({
  size = 44,
  moodOverride = null,
  enableEyeTracking = true,
  enableBlink = true,
  className = "",
  alt = "夥伴頭像",
}) => {
  const activePack = useAvatarStore((s) => s.activePack);
  const activeManifest = useAvatarStore((s) => s.activeManifest);
  const storeEyeTracking = useAvatarStore((s) => s.eyeTrackingEnabled);
  const storeBlink = useAvatarStore((s) => s.blinkEnabled);
  const manualPreviewMood = useAvatarStore((s) => s.manualPreviewMood);
  const isAgentThinking = useAvatarStore((s) => s.isAgentThinking);
  const thinkingVariant = useAvatarStore((s) => s.thinkingVariant);
  const transientMood = useAvatarStore((s) => s.transientMood);
  const idleStage = useAvatarStore((s) => s.idleStage);

  const cubicState = useCubicStore((s) => s.state);
  const pomodoroStatus = useCubicStore((s) => s.pomodoroPayload.status);
  const breakAction = useCubicStore((s) => s.breakPayload.avatar_action);
  const notifyMood = useCubicStore((s) => s.notifyPayload.avatar_mood);

  const reducedMotion = usePrefersReducedMotion();
  const [imgFailed, setImgFailed] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const pupilsRef = useRef<HTMLImageElement | null>(null);

  const effectiveMood = useMemo(
    () =>
      moodOverride ??
      resolveEffectiveMood({
        manualPreviewMood,
        isAgentThinking,
        thinkingVariant,
        transientMood,
        idleStage,
        cubicState,
        pomodoroStatus,
        breakAction,
        notifyMood,
      }),
    [
      moodOverride,
      manualPreviewMood,
      isAgentThinking,
      thinkingVariant,
      transientMood,
      idleStage,
      cubicState,
      pomodoroStatus,
      breakAction,
      notifyMood,
    ]
  );

  const baseVisual = useMemo(
    () => (activeManifest && activePack ? resolveMoodVisual(activeManifest, activePack.baseUrl, effectiveMood) : null),
    [activeManifest, activePack, effectiveMood]
  );

  const blinkMoodId = activeManifest?.eyeTracking?.blinkMood || "blink";
  const canBlink = Boolean(
    baseVisual?.mode === "layered" &&
      activeManifest &&
      activePack &&
      enableBlink &&
      storeBlink &&
      !reducedMotion &&
      activeManifest.moods[blinkMoodId]
  );

  const isBlinking = useNaturalBlink(canBlink, activeManifest);

  const displayedVisual = useMemo(() => {
    if (isBlinking && canBlink && activeManifest && activePack) {
      return resolveMoodVisual(activeManifest, activePack.baseUrl, blinkMoodId) ?? baseVisual;
    }
    return baseVisual;
  }, [isBlinking, canBlink, activeManifest, activePack, blinkMoodId, baseVisual]);

  useEffect(() => {
    setImgFailed(false);
  }, [activePack?.id, baseVisual?.moodId]);

  const eyeActive = Boolean(
    displayedVisual?.mode === "layered" &&
      displayedVisual.pupilsUrl &&
      enableEyeTracking &&
      storeEyeTracking &&
      !reducedMotion &&
      activeManifest?.eyeTracking?.enabled !== false
  );

  usePupilTracking(eyeActive, activeManifest, size, containerRef, pupilsRef);

  const showFallback = !activePack || !activeManifest || !displayedVisual || imgFailed;
  const sparklePx = Math.max(14, Math.round(size * 0.42));

  return (
    <div
      ref={containerRef}
      style={{ width: size, height: size }}
      className={`relative rounded-full overflow-hidden shrink-0 select-none ${
        showFallback ? "" : getBackdropToneClass(effectiveMood)
      } ${className}`}
    >
      {showFallback ? (
        <span
          aria-hidden="true"
          className="absolute inset-0 bg-gradient-to-br from-[#EDA284] via-[#D97757] to-[#B95D3E] dark:from-[#E88D6D] dark:via-[#D06E4E] dark:to-[#964930] flex items-center justify-center"
        >
          <span className="absolute inset-1 rounded-full border border-white/25 animate-pulse" />
          <Sparkles style={{ width: sparklePx, height: sparklePx }} className="text-white/95 drop-shadow-sm" strokeWidth={1.9} />
        </span>
      ) : displayedVisual.mode === "layered" ? (
        <>
          <img src={displayedVisual.baseUrl} alt={alt} draggable={false} onError={() => setImgFailed(true)} className={`${LAYER_IMG_CLS} z-0`} />
          {displayedVisual.pupilsUrl && (
            <img ref={pupilsRef} src={displayedVisual.pupilsUrl} alt="" aria-hidden="true" draggable={false} className={`${LAYER_IMG_CLS} z-10 will-change-transform`} />
          )}
          {displayedVisual.overlayUrl && (
            <img src={displayedVisual.overlayUrl} alt="" aria-hidden="true" draggable={false} className={`${LAYER_IMG_CLS} z-20`} />
          )}
        </>
      ) : (
        <img
          key={displayedVisual.imageUrl}
          src={displayedVisual.imageUrl}
          alt={alt}
          draggable={false}
          onError={() => setImgFailed(true)}
          className={`${LAYER_IMG_CLS} z-10 transition-opacity duration-150`}
        />
      )}
    </div>
  );
};
