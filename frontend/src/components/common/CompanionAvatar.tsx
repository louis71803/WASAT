import React, { useEffect, useMemo, useState } from "react";
import { Sparkles } from "lucide-react";
import { AvatarFxOverlay } from "@/components/common/AvatarFxOverlay";
import { IkiAvatarCanvas, type AvatarFramingMode } from "@/components/common/IkiAvatarCanvas";
import { resolveEffectivePerformance, useAvatarStore } from "@/stores/useAvatarStore";
import { useCubicStore } from "@/stores/useCubicStore";

export interface CompanionAvatarProps {
  size?: number;
  fillContainer?: boolean;
  compact?: boolean;
  framing?: AvatarFramingMode;
  roundedClass?: string;
  className?: string;
  alt?: string;
}

export const CompanionAvatar: React.FC<CompanionAvatarProps> = ({
  size = 46,
  fillContainer = false,
  compact = false,
  framing = "avatar",
  roundedClass = "rounded-full",
  className = "",
  alt = "夥伴角色",
}) => {
  const s = useAvatarStore();
  const cubicState = useCubicStore((c) => c.state);
  const pomodoroStatus = useCubicStore((c) => c.pomodoroPayload.status);
  const breakAction = useCubicStore((c) => c.breakPayload.avatar_action);
  const [webglFailed, setWebglFailed] = useState(false);

  useEffect(() => {
    setWebglFailed(false);
  }, [s.activePack?.id, s.runtimeChannel]);

  const perf = useMemo(
    () =>
      resolveEffectivePerformance({
        studioOverrideActive: s.studioOverrideActive,
        cueActive: s.cueActive,
        activeExpression: s.activeExpression,
        activeLoop: s.activeLoop,
        outerParticle: s.outerParticle,
        isUserTyping: s.isUserTyping,
        isAgentThinking: s.isAgentThinking,
        idleStage: s.idleStage,
        cubicState,
        pomodoroStatus,
        breakAction,
      }),
    [
      s.studioOverrideActive,
      s.cueActive,
      s.activeExpression,
      s.activeLoop,
      s.outerParticle,
      s.isUserTyping,
      s.isAgentThinking,
      s.idleStage,
      cubicState,
      pomodoroStatus,
      breakAction,
    ]
  );

  const pack = s.activePack;
  const showFallback = !pack || webglFailed;
  const sparklePx = Math.max(16, Math.round(size * 0.42));

  return (
    <div
      role="img"
      aria-label={alt}
      style={fillContainer ? undefined : { width: size, height: size }}
      className={`relative isolate shrink-0 select-none ${fillContainer ? "w-full h-full" : ""} ${className}`}
    >
      <div className={`relative w-full h-full overflow-hidden ${roundedClass}`}>
        {!pack || webglFailed ? (
          <span
            aria-hidden="true"
            className="absolute inset-0 bg-gradient-to-br from-[#EDA284] via-[#D97757] to-[#B95D3E] dark:from-[#E88D6D] dark:via-[#D06E4E] dark:to-[#964930] flex items-center justify-center"
          >
            <span className="absolute inset-1 rounded-full border border-white/25 animate-pulse" />
            <Sparkles style={{ width: sparklePx, height: sparklePx }} className="text-white/95 drop-shadow-sm" strokeWidth={1.9} />
          </span>
        ) : (
          <IkiAvatarCanvas
            ikiUrl={pack.ikiUrl}
            runtimeChannel={s.runtimeChannel}
            expression={perf.expression}
            defaultExpression={pack.customSemantics?.defaultExpression ?? null}
            loop={perf.loop}
            motionQueue={s.motionQueue}
            fxOverrides={s.fxOverrides}
            mouthOpen={s.mouthOpenOverride}
            eyeTrackingEnabled={s.eyeTrackingEnabled}
            framing={framing}
            framingOverride={pack.customSemantics?.framingOverride ?? null}
            onRuntimeStatus={s.setRuntimeStatus}
            onError={() => setWebglFailed(true)}
          />
        )}
      </div>
      {!showFallback && (
        <AvatarFxOverlay particle={perf.outerParticle} compact={compact || size < 64} />
      )}
    </div>
  );
};
