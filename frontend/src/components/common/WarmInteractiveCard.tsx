import React, { useRef, useState } from "react";

export type WarmGlowTone = "terracotta" | "sage" | "amber" | "neutral";
export type WarmCardPadding = "none" | "sm" | "md";

interface Props {
  children: React.ReactNode;
  id?: string;
  className?: string;
  contentClassName?: string;
  glowTone?: WarmGlowTone;
  padding?: WarmCardPadding;
  mascotRail?: string;
  dataTourId?: string;
}

interface CardRipple {
  id: number;
  x: number;
  y: number;
  size: number;
}

const INTERACTIVE_SELECTOR =
  "input, textarea, select, option, button, a, label, [role='button']";

const PADDING_CLASSES: Record<WarmCardPadding, string> = {
  none: "",
  sm: "p-3.5",
  md: "p-4",
};

const TONE_TINTS: Record<
  WarmGlowTone,
  { wash: string; hoverGlow: string; rippleFill: string }
> = {
  terracotta: {
    wash: "bg-[radial-gradient(ellipse_at_top_left,rgba(217,119,87,0.08),transparent_58%)] dark:bg-[radial-gradient(ellipse_at_top_left,rgba(232,141,109,0.09),transparent_58%)]",
    hoverGlow: "rgba(217, 119, 87, 0.16)",
    rippleFill: "radial-gradient(circle, rgba(217, 119, 87, 0.14) 0%, rgba(217, 119, 87, 0.05) 48%, transparent 72%)",
  },
  sage: {
    wash: "bg-[radial-gradient(ellipse_at_top_left,rgba(79,138,110,0.08),transparent_58%)] dark:bg-[radial-gradient(ellipse_at_top_left,rgba(110,176,143,0.09),transparent_58%)]",
    hoverGlow: "rgba(79, 138, 110, 0.16)",
    rippleFill: "radial-gradient(circle, rgba(79, 138, 110, 0.14) 0%, rgba(79, 138, 110, 0.05) 48%, transparent 72%)",
  },
  amber: {
    wash: "bg-[radial-gradient(ellipse_at_top_left,rgba(217,155,75,0.08),transparent_58%)] dark:bg-[radial-gradient(ellipse_at_top_left,rgba(230,169,114,0.09),transparent_58%)]",
    hoverGlow: "rgba(217, 155, 75, 0.16)",
    rippleFill: "radial-gradient(circle, rgba(217, 155, 75, 0.14) 0%, rgba(217, 155, 75, 0.05) 48%, transparent 72%)",
  },
  neutral: {
    wash: "bg-[radial-gradient(ellipse_at_top_left,rgba(160,144,126,0.07),transparent_58%)] dark:bg-[radial-gradient(ellipse_at_top_left,rgba(180,165,148,0.07),transparent_58%)]",
    hoverGlow: "rgba(180, 155, 130, 0.14)",
    rippleFill: "radial-gradient(circle, rgba(160, 144, 126, 0.13) 0%, rgba(160, 144, 126, 0.04) 48%, transparent 72%)",
  },
};

export const WarmInteractiveCard: React.FC<Props> = ({
  children,
  id,
  className = "",
  contentClassName = "",
  glowTone = "terracotta",
  padding = "md",
  mascotRail,
  dataTourId,
}) => {
  const cardRef = useRef<HTMLDivElement | null>(null);
  const nextIdRef = useRef(1);
  const [ripples, setRipples] = useState<CardRipple[]>([]);
  const tone = TONE_TINTS[glowTone];

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const el = cardRef.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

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

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    const el = cardRef.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (e.target instanceof Element && e.target.closest(INTERACTIVE_SELECTOR)) return;

    const rect = el.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height) * 1.4;
    const id = nextIdRef.current++;
    const ripple: CardRipple = {
      id,
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
      size,
    };
    setRipples((prev) => [...prev.slice(-2), ripple]);
  };

  return (
    <div
      id={id}
      ref={cardRef}
      data-mascot-rail={mascotRail}
      data-tour-id={dataTourId}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      onPointerDown={handlePointerDown}
      className={`wasat-interactive-card relative overflow-hidden rounded-2xl bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md border border-dashed border-[#DFD4C4]/90 dark:border-[#3A342E]/90 text-[var(--wasat-text)] ${PADDING_CLASSES[padding]} ${className}`}
    >
      {/* Subtle static ambient wash tint */}
      <div aria-hidden="true" className={`pointer-events-none absolute inset-0 ${tone.wash}`} />
      {/* Dynamic hover edge warm highlight */}
      <div aria-hidden="true" className="wasat-interactive-card-glow pointer-events-none absolute inset-0" />
      {/* Soft cross-layer click ripple (bubbles seamlessly to AmbientDotWave) */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit]">
        {ripples.map((rp) => (
          <span
            key={rp.id}
            onAnimationEnd={() => setRipples((prev) => prev.filter((item) => item.id !== rp.id))}
            style={{
              left: `${rp.x}px`,
              top: `${rp.y}px`,
              width: `${rp.size}px`,
              height: `${rp.size}px`,
              background: tone.rippleFill,
            }}
            className="wasat-card-ripple-wave absolute rounded-full pointer-events-none"
          />
        ))}
      </div>
      <div className={`relative z-10 h-full ${contentClassName}`}>{children}</div>
    </div>
  );
};
