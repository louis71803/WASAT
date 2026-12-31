import type { MascotPaletteKey } from "@/stores/useMascotStore";

/** Standard rendered pixel box for the 16x16 M3-B sprite */
export const MASCOT_SIZE_PX = 40;

/** Lowest foot pixels occupy row y=14 (leaving 1 transparent bottom row y=15) */
export const MASCOT_FOOT_INSET_RATIO = 1 / 16;

export interface MascotPalette {
  body: string;
  accent: string;
  eye: string;
  shine: string;
  blush: string;
  scarfTop: string;
  scarfTrim: string;
  scarfAccent: string;
  fxStar: string;
  fxZ: string;
}

type ThemeBucket = "light" | "dark";

const LIGHT_WARM: MascotPalette = {
  body: "#D97757", accent: "#4F8A6E", eye: "#2C2621", shine: "#FFFDF9", blush: "#EFA38C",
  scarfTop: "#D8CCB8", scarfTrim: "#AFA08A", scarfAccent: "#4F8A6E", fxStar: "#D97757", fxZ: "#6E6257",
};

const LIGHT_CASTOR: MascotPalette = {
  body: "#4F8A6E", accent: "#8CC4A8", eye: "#2C2621", shine: "#FFFDF9", blush: "#E4A698",
  scarfTop: "#CFC3AE", scarfTrim: "#A3947C", scarfAccent: "#8CC4A8", fxStar: "#8CC4A8", fxZ: "#6E6257",
};

const LIGHT_POLLUX: MascotPalette = {
  body: "#D97757", accent: "#F2C166", eye: "#2C2621", shine: "#FFFDF9", blush: "#F09C84",
  scarfTop: "#564D45", scarfTrim: "#342E29", scarfAccent: "#F2C166", fxStar: "#F2C166", fxZ: "#6E6257",
};

/** Exact M3-B (Warm Oat Scarf, no-outline) 6-state warns=0 color table */
export const MASCOT_PALETTES: Record<ThemeBucket, Record<MascotPaletteKey, MascotPalette>> = {
  light: {
    warm: LIGHT_WARM,
    castor: LIGHT_CASTOR,
    pollux: LIGHT_POLLUX,
  },
  dark: {
    warm: { ...LIGHT_WARM, fxZ: "#B6ABA0" },
    castor: { ...LIGHT_CASTOR, fxZ: "#B6ABA0" },
    pollux: { ...LIGHT_POLLUX, scarfTop: "#786B5E", scarfTrim: "#4E443C", fxZ: "#B6ABA0" },
  },
};

export function getMascotPalette(darkMode: boolean, key: MascotPaletteKey): MascotPalette {
  return MASCOT_PALETTES[darkMode ? "dark" : "light"][key];
}
