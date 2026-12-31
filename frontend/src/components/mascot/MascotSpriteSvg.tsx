import React from "react";
import { MASCOT_SIZE_PX, type MascotPalette } from "@/components/mascot/mascotPalettes";
import "@/styles/mascot.css";

export type MascotVisualState = "idle" | "walk" | "sleep" | "react" | "hop";
export type MascotFacing = "right" | "left";

type ColorToken = "P" | "A" | "E" | "W" | "B" | "Q" | "T" | "K" | "X" | "Z";
interface Pixel { x: number; y: number; c: ColorToken }

function parseGrid(rows: readonly string[], yOffset = 0): readonly Pixel[] {
  const out: Pixel[] = [];
  for (let y = 0; y < rows.length; y++) {
    const row = rows[y];
    for (let x = 0; x < row.length; x++) {
      const ch = row[x];
      if (ch !== "." && ch !== " ") out.push({ x, y: y + yOffset, c: ch as ColorToken });
    }
  }
  return out;
}

const BASE_PIXELS = parseGrid([
  "......PPPPPP....",
  "....PPPPPPPPPP..",
  "...PPPPPPPPPPPP.",
  "...PPPPPPPPPPPP.",
  "...PPPPPPPPPPPP.",
  "...PBPPPPPPPPBP.",
  "...QQQQQQQQQQQQ.",
  "....TTTTKKTTTT..",
  "......PPPPPP....",
], 4);

const STAR_PIXELS = parseGrid([
  "........A.......",
  ".......AWA......",
  "........A.......",
], 0);

const EYES_OPEN: readonly Pixel[] = [
  { x: 5, y: 7, c: "W" }, { x: 6, y: 7, c: "E" }, { x: 5, y: 8, c: "E" }, { x: 6, y: 8, c: "E" },
  { x: 11, y: 7, c: "W" }, { x: 12, y: 7, c: "E" }, { x: 11, y: 8, c: "E" }, { x: 12, y: 8, c: "E" },
];

const EYES_CLOSED: readonly Pixel[] = [
  { x: 5, y: 8, c: "E" }, { x: 6, y: 8, c: "E" },
  { x: 11, y: 8, c: "E" }, { x: 12, y: 8, c: "E" },
];

const FRAME_A: readonly Pixel[] = [
  { x: 6, y: 13, c: "P" }, { x: 7, y: 13, c: "P" }, { x: 6, y: 14, c: "P" }, { x: 7, y: 14, c: "P" },
  { x: 10, y: 13, c: "P" }, { x: 11, y: 13, c: "P" }, { x: 10, y: 14, c: "P" }, { x: 11, y: 14, c: "P" },
  { x: 2, y: 10, c: "Q" }, { x: 1, y: 11, c: "Q" }, { x: 0, y: 12, c: "Q" },
  { x: 2, y: 11, c: "T" }, { x: 1, y: 12, c: "T" }, { x: 0, y: 13, c: "K" },
];

const FRAME_B: readonly Pixel[] = [
  { x: 5, y: 13, c: "P" }, { x: 6, y: 13, c: "P" }, { x: 5, y: 14, c: "P" },
  { x: 11, y: 13, c: "P" }, { x: 12, y: 13, c: "P" }, { x: 12, y: 14, c: "P" },
  { x: 2, y: 10, c: "Q" }, { x: 1, y: 10, c: "Q" },
  { x: 2, y: 11, c: "T" }, { x: 1, y: 11, c: "T" }, { x: 0, y: 10, c: "K" },
];

const FRAME_HOP: readonly Pixel[] = [
  { x: 6, y: 13, c: "P" }, { x: 7, y: 13, c: "P" }, { x: 10, y: 13, c: "P" }, { x: 11, y: 13, c: "P" },
  { x: 2, y: 10, c: "Q" }, { x: 1, y: 10, c: "Q" },
  { x: 2, y: 11, c: "T" }, { x: 1, y: 11, c: "T" }, { x: 0, y: 10, c: "K" },
];

const FX_SLEEP_Z: readonly Pixel[] = [
  { x: 12, y: -1, c: "Z" }, { x: 13, y: -1, c: "Z" }, { x: 14, y: -1, c: "Z" },
  { x: 13, y: 0, c: "Z" },
  { x: 12, y: 1, c: "Z" }, { x: 13, y: 1, c: "Z" }, { x: 14, y: 1, c: "Z" },
];

const FX_REACT_STAR: readonly Pixel[] = [
  { x: 13, y: -2, c: "X" },
  { x: 12, y: -1, c: "X" }, { x: 13, y: -1, c: "W" }, { x: 14, y: -1, c: "X" },
  { x: 13, y: 0, c: "X" },
];

function colorOf(p: MascotPalette, token: ColorToken): string {
  switch (token) {
    case "P": return p.body;
    case "A": return p.accent;
    case "E": return p.eye;
    case "W": return p.shine;
    case "B": return p.blush;
    case "Q": return p.scarfTop;
    case "T": return p.scarfTrim;
    case "K": return p.scarfAccent;
    case "X": return p.fxStar;
    case "Z": return p.fxZ;
  }
}

function renderPixels(pixels: readonly Pixel[], palette: MascotPalette, prefix: string) {
  return pixels.map((px, i) => (
    <rect key={`${prefix}-${i}`} x={px.x} y={px.y} width={1} height={1} fill={colorOf(palette, px.c)} />
  ));
}

export interface MascotSpriteSvgProps {
  state: MascotVisualState;
  facing: MascotFacing;
  isBlinking: boolean;
  palette: MascotPalette;
  size?: number;
  reactBurstKey?: number;
}

export const MascotSpriteSvg: React.FC<MascotSpriteSvgProps> = React.memo(({
  state,
  facing,
  isBlinking,
  palette,
  size = MASCOT_SIZE_PX,
  reactBurstKey = 0,
}) => {
  const closedEyes = state === "sleep" || isBlinking;
  const flipTransform = facing === "left" ? "translate(16 0) scale(-1 1)" : undefined;

  return (
    <span className={`inline-flex items-center justify-center leading-none wasat-mascot-state-${state}`}>
      <svg viewBox="0 0 16 16" width={size} height={size} shapeRendering="crispEdges" className="wasat-mascot-svg" aria-hidden="true">
        <g transform={flipTransform}>
          <g>{renderPixels(BASE_PIXELS, palette, "b")}</g>
          <g className="wasat-mascot-star">{renderPixels(STAR_PIXELS, palette, "s")}</g>
          {state === "hop" ? (
            <g>{renderPixels(FRAME_HOP, palette, "h")}</g>
          ) : state === "walk" ? (
            <>
              <g className="wasat-mascot-frame-a">{renderPixels(FRAME_A, palette, "fa")}</g>
              <g className="wasat-mascot-frame-b">{renderPixels(FRAME_B, palette, "fb")}</g>
            </>
          ) : (
            <g>{renderPixels(FRAME_A, palette, "fa")}</g>
          )}
          <g>{renderPixels(closedEyes ? EYES_CLOSED : EYES_OPEN, palette, "e")}</g>
        </g>
        {state === "sleep" && <g className="wasat-mascot-fx-sleep">{renderPixels(FX_SLEEP_Z, palette, "z")}</g>}
        {state === "react" && (
          <g key={`rx-${reactBurstKey}`} className="wasat-mascot-fx-react">
            {renderPixels(FX_REACT_STAR, palette, "r")}
          </g>
        )}
      </svg>
    </span>
  );
});

MascotSpriteSvg.displayName = "MascotSpriteSvg";
