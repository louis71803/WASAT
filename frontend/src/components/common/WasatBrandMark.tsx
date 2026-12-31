import React, { useId } from "react";

export interface WasatLogoIconProps {
  size?: number;
  className?: string;
}

/**
 * L8 — Folded Origami Double-Wing Squircle (W.A.S.A.T. official app icon).
 * Keeps the pure solid warm-gold 4-point star for crisp legibility down to 16px.
 */
export const WasatLogoIcon: React.FC<WasatLogoIconProps> = ({
  size = 36,
  className = "",
}) => (
  <svg
    viewBox="0 0 64 64"
    width={size}
    height={size}
    fill="none"
    role="img"
    aria-label="W.A.S.A.T. Logo"
    className={`shrink-0 block ${className}`.trim()}
  >
    <rect
      x="1"
      y="1"
      width="62"
      height="62"
      rx="16"
      fill="#1F1B18"
      strokeWidth="1.25"
      className="stroke-transparent dark:stroke-[#3A342E]"
    />
    <g transform="translate(32 32) scale(0.84) translate(-32 -32)">
      <path d="M 11.2 24.0 Q 11.2 22.0 13.0 23.0 L 29.8 32.6 Q 31.0 33.3 31.0 34.8 L 31.0 51.2 Q 31.0 53.0 29.3 52.1 L 12.6 42.8 Q 11.2 42.0 11.2 40.4 Z" fill="#5E9E7F" />
      <path d="M 52.8 24.0 Q 52.8 22.0 51.0 23.0 L 34.2 32.6 Q 33.0 33.3 33.0 34.8 L 33.0 51.2 Q 33.0 53.0 34.7 52.1 L 51.4 42.8 Q 52.8 42.0 52.8 40.4 Z" fill="#DE7F60" />
      <path d="M 16.5 28.0 L 27.6 34.4 L 27.6 43.2 Z" fill="#FFFDF9" opacity="0.36" />
      <path d="M 47.5 28.0 L 36.4 34.4 L 36.4 43.2 Z" fill="#FFFDF9" opacity="0.36" />
      <path d="M 32 10.2 Q 33.7 19.3 42.8 21.0 Q 33.7 22.7 32 31.8 Q 30.3 22.7 21.2 21.0 Q 30.3 19.3 32 10.2 Z" fill="#F2C166" />
    </g>
  </svg>
);

export interface WasatWordmarkProps {
  height?: number;
  showSubtitle?: boolean;
  className?: string;
}

const SERIF_FONT_STACK =
  'Georgia, "Palatino Linotype", "Iowan Old Style", "Times New Roman", serif';

/**
 * M2 — Georgia 12-degree Full-Mirror Wordmark (W A [★S] A T).
 * Uses a true transparent SVG <mask> for the center Star-S cutout so it blends on any backdrop.
 */
export const WasatWordmark: React.FC<WasatWordmarkProps> = ({
  height = 22,
  showSubtitle = false,
  className = "",
}) => {
  const maskId = `wasat-star-s-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const starWidth = Number(((height * 44) / 46).toFixed(2));
  const gap = Number((height * 0.087).toFixed(2));
  const starShiftY = Number((height * 0.043).toFixed(2));
  const subFontSize = Math.max(9, Number((height * 0.24).toFixed(1)));
  const glyphBase: React.CSSProperties = {
    display: "inline-block",
    transformOrigin: "center bottom",
  };

  return (
    <span
      className={`inline-flex flex-col items-start select-none ${className}`.trim()}
      aria-label="W.A.S.A.T."
    >
      <span
        className="inline-flex items-center whitespace-nowrap leading-none font-semibold not-italic"
        style={{ fontFamily: SERIF_FONT_STACK, fontSize: `${height}px`, letterSpacing: "0.08em" }}
      >
        <span
          className="text-[#4F8A6E] dark:text-[#6EB08F]"
          style={{ ...glyphBase, transform: "skewX(-12deg) scaleX(-1)", marginRight: `${gap}px` }}
        >
          W
        </span>
        <span
          className="text-[#1F1B18] dark:text-[#F2ECE4]"
          style={{ ...glyphBase, transform: "skewX(-12deg)", marginRight: `${gap}px` }}
        >
          A
        </span>
        <svg
          width={starWidth}
          height={height}
          viewBox="0 0 44 46"
          fill="none"
          aria-hidden="true"
          className="shrink-0 overflow-visible text-[#E5A93C] dark:text-[#F2C166]"
          style={{ margin: `0 ${gap}px`, transform: `translateY(${starShiftY}px)` }}
        >
          <defs>
            <mask id={maskId}>
              <rect x="0" y="0" width="44" height="46" fill="white" />
              <path d="M 36.5 14.2 C 29.5 14.8, 22.6 15.6, 18.4 17.8" fill="none" stroke="black" strokeWidth="3.8" strokeLinecap="round" />
              <path d="M 7.5 31.8 C 14.5 31.2, 21.4 30.4, 25.6 28.2" fill="none" stroke="black" strokeWidth="3.8" strokeLinecap="round" />
            </mask>
          </defs>
          <path
            d="M 22.0 2.0 Q 24.8 19.8 42.0 23.0 Q 24.8 26.2 22.0 44.0 Q 19.2 26.2 2.0 23.0 Q 19.2 19.8 22.0 2.0 Z"
            fill="currentColor"
            mask={`url(#${maskId})`}
          />
        </svg>
        <span
          className="text-[#1F1B18] dark:text-[#F2ECE4]"
          style={{ ...glyphBase, transform: "skewX(12deg) scaleX(-1)", marginLeft: `${gap}px` }}
        >
          A
        </span>
        <span
          className="text-[#D97757] dark:text-[#E88D6D]"
          style={{ ...glyphBase, transform: "skewX(12deg)", marginLeft: `${gap}px`, letterSpacing: 0 }}
        >
          T
        </span>
      </span>

      {showSubtitle && (
        <span
          className="uppercase font-semibold whitespace-nowrap text-[var(--wasat-text-muted)]"
          style={{
            marginTop: `${Math.max(4, Number((height * 0.2).toFixed(1)))}px`,
            fontSize: `${subFontSize}px`,
            letterSpacing: "0.22em",
            lineHeight: 1.2,
          }}
        >
          WARM PERSONAL LIFE COMPANION
        </span>
      )}
    </span>
  );
};
