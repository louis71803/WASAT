import React from "react";
import type { OuterParticleType } from "@/api/avatarAssets";

interface Props {
  particle: OuterParticleType;
  compact?: boolean;
}

export const AvatarFxOverlay: React.FC<Props> = ({ particle, compact = false }) => {
  if (particle === "none") return null;

  const baseCls =
    "pointer-events-none select-none absolute font-extrabold leading-none drop-shadow-sm";

  if (particle === "zzz") {
    return (
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-visible z-20">
        <span
          className={`${baseCls} right-0 top-0 text-[#756B61] dark:text-[#C5BBB0] wasat-fx-float-a ${
            compact ? "text-[9px]" : "text-xs"
          }`}
        >
          Z
        </span>
        {!compact && (
          <span
            className={`${baseCls} -right-1 -top-2.5 text-[#9A8E80] dark:text-[#A3988C] text-[10px] wasat-fx-float-b`}
          >
            z
          </span>
        )}
      </div>
    );
  }

  if (particle === "music") {
    return (
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-visible z-20">
        <span
          className={`${baseCls} right-0.5 top-0 text-[#4F8A6E] dark:text-[#6EB08F] wasat-fx-float-a ${
            compact ? "text-[10px]" : "text-sm"
          }`}
        >
          ♪
        </span>
        {!compact && (
          <span
            className={`${baseCls} right-4 -top-2 text-[#D97757] dark:text-[#E88D6D] text-xs wasat-fx-float-b`}
          >
            ♫
          </span>
        )}
      </div>
    );
  }

  if (particle === "sparkle") {
    return (
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-visible z-20">
        <span
          className={`${baseCls} right-0 top-0 text-amber-500 dark:text-amber-300 wasat-fx-twinkle ${
            compact ? "text-[10px]" : "text-sm"
          }`}
        >
          ✦
        </span>
        {!compact && (
          <span
            className={`${baseCls} left-1 top-1 text-[#D97757] dark:text-[#E88D6D] text-[10px] wasat-fx-float-b`}
          >
            ✦
          </span>
        )}
      </div>
    );
  }

  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-visible z-20">
      <span
        className={`${baseCls} right-0.5 top-0 text-[#E07A68] dark:text-[#F29A88] wasat-fx-float-a ${
          compact ? "text-[10px]" : "text-sm"
        }`}
      >
        ♡
      </span>
    </div>
  );
};
