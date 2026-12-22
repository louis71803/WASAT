import React, { useRef } from "react";

export type WarmGlowTone = "terracotta" | "sage" | "amber" | "neutral";
export type WarmCardPadding = "none" | "sm" | "md";

interface Props {
  children: React.ReactNode;
  className?: string;
  glowTone?: WarmGlowTone;
  padding?: WarmCardPadding;
}

const PADDING_CLASSES: Record<WarmCardPadding, string> = {
  none: "",
  sm: "p-4",
  md: "p-5",
};

const TONE_TINTS: Record<WarmGlowTone, { wash: string; hoverGlow: string }> = {
  terracotta: {
    wash: "bg-[radial-gradient(ellipse_at_top_left,rgba(217,119,87,0.08),transparent_58%)] dark:bg-[radial-gradient(ellipse_at_top_left,rgba(232,141,109,0.09),transparent_58%)]",
    hoverGlow: "rgba(217, 119, 87, 0.16)",
  },
  sage: {
    wash: "bg-[radial-gradient(ellipse_at_top_left,rgba(79,138,110,0.08),transparent_58%)] dark:bg-[radial-gradient(ellipse_at_top_left,rgba(110,176,143,0.09),transparent_58%)]",
    hoverGlow: "rgba(79, 138, 110, 0.16)",
  },
  amber: {
    wash: "bg-[radial-gradient(ellipse_at_top_left,rgba(217,155,75,0.08),transparent_58%)] dark:bg-[radial-gradient(ellipse_at_top_left,rgba(230,169,114,0.09),transparent_58%)]",
    hoverGlow: "rgba(217, 155, 75, 0.16)",
  },
  neutral: {
    wash: "bg-[radial-gradient(ellipse_at_top_left,rgba(160,144,126,0.07),transparent_58%)] dark:bg-[radial-gradient(ellipse_at_top_left,rgba(180,165,148,0.07),transparent_58%)]",
    hoverGlow: "rgba(180, 155, 130, 0.14)",
  },
};

export const WarmInteractiveCard: React.FC<Props> = ({
  children,
  className = "",
  glowTone = "terracotta",
  padding = "md",
}) => {
  const cardRef = useRef<HTMLDivElement | null>(null);
  const tone = TONE_TINTS[glowTone];

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const el = cardRef.current;
    if (!el) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const rect = el.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;

    const relX = e.clientX - rect.left;
    const relY = e.clientY - rect.top;
    const nx = (relX / rect.width) * 2 - 1;
    const ny = (relY / rect.height) * 2 - 1;
    const edgeFactor = Math.min(1, 0.35 + Math.hypot(nx, ny) * 0.65);

    el.style.setProperty("--mx", `${relX.toFixed(1)}px`);
    el.style.setProperty("--my", `${relY.toFixed(1)}px`);
    el.style.setProperty("--sx", `${(nx * 10).toFixed(1)}px`);
    el.style.setProperty("--sy", `${(ny * 10).toFixed(1)}px`);
    el.style.setProperty("--edge", edgeFactor.toFixed(2));
    el.style.setProperty("--card-glow", tone.hoverGlow);
  };

  const handlePointerLeave = () => {
    const el = cardRef.current;
    if (!el) return;
    el.style.setProperty("--sx", "0px");
    el.style.setProperty("--sy", "0px");
    el.style.setProperty("--edge", "0.4");
  };

  return (
    <div
      ref={cardRef}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      className={`wasat-interactive-card relative overflow-hidden rounded-2xl bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md border border-dashed border-[#DFD4C4]/90 dark:border-[#3A342E]/90 text-[var(--wasat-text)] ${PADDING_CLASSES[padding]} ${className}`}
    >
      {/* Subtle static ambient wash tint */}
      <div
        aria-hidden="true"
        className={`pointer-events-none absolute inset-0 ${tone.wash}`}
      />
      {/* Dynamic hover edge warm highlight */}
      <div
        aria-hidden="true"
        className="wasat-interactive-card-glow pointer-events-none absolute inset-0"
      />
      <div className="relative z-10 h-full">{children}</div>
    </div>
  );
};
