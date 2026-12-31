import React from "react";

interface Props {
  active: boolean;
  status: string;
  ratio: number;
  size: number;
  compact?: boolean;
}

export const PomodoroAvatarRing: React.FC<Props> = ({
  active,
  status,
  ratio,
  size,
  compact = false,
}) => {
  if (!active || size <= 0) return null;

  const pad = 4;
  const box = size + pad * 2;
  const half = box / 2;
  const strokeWidth = compact ? 2 : 2.5;
  const radius = Math.max(1, half - strokeWidth / 2);
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(1, ratio));
  const dashOffset = circumference * (1 - clamped);
  const isPaused = status === "paused";

  return (
    <svg
      aria-hidden="true"
      viewBox={`0 0 ${box} ${box}`}
      className="pointer-events-none absolute -inset-[4px] z-30 h-[calc(100%+8px)] w-[calc(100%+8px)] overflow-visible"
    >
      <circle
        cx={half}
        cy={half}
        r={radius}
        fill="none"
        strokeWidth={strokeWidth}
        className="stroke-[#4F8A6E]/[0.16] dark:stroke-[#6EB08F]/[0.16]"
      />
      <circle
        cx={half}
        cy={half}
        r={radius}
        fill="none"
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeDasharray={circumference}
        strokeDashoffset={dashOffset}
        transform={`rotate(-90 ${half} ${half})`}
        className={`transition-[stroke-dashoffset] duration-700 ease-linear ${
          isPaused
            ? "stroke-[#D4954A]"
            : "stroke-[#4F8A6E] dark:stroke-[#6EB08F]"
        }`}
      />
    </svg>
  );
};
