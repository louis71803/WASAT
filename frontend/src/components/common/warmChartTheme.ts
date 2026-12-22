import type { CSSProperties } from "react";

export const WARM_CHART_PALETTE: readonly string[] = [
  "#D97757",
  "#4F8A6E",
  "#D4954A",
  "#8B7D6B",
  "#C86D51",
  "#6D9B83",
];

export interface WarmChartTheme {
  palette: readonly string[];
  gridStroke: string;
  tickFill: string;
  barCursor: { fill: string; radius: number };
  tooltipContentStyle: CSSProperties;
  tooltipItemStyle: CSSProperties;
  tooltipLabelStyle: CSSProperties;
}

export function getWarmChartTheme(darkMode: boolean): WarmChartTheme {
  return {
    palette: WARM_CHART_PALETTE,
    gridStroke: darkMode ? "rgba(163, 152, 140, 0.16)" : "#E5DDD0",
    tickFill: darkMode ? "#A3988C" : "#756B61",
    barCursor: {
      fill: darkMode ? "rgba(232, 141, 109, 0.14)" : "rgba(217, 119, 87, 0.10)",
      radius: 8,
    },
    tooltipContentStyle: {
      borderRadius: "12px",
      backgroundColor: darkMode ? "rgba(33, 30, 27, 0.96)" : "rgba(255, 253, 249, 0.96)",
      border: `1px solid ${darkMode ? "#342F2A" : "#E5DDD0"}`,
      boxShadow: darkMode
        ? "0 10px 26px -8px rgba(0, 0, 0, 0.55)"
        : "0 10px 26px -8px rgba(44, 38, 33, 0.16)",
      fontSize: "12px",
      color: darkMode ? "#F2ECE4" : "#2C2621",
      padding: "8px 12px",
    },
    tooltipItemStyle: {
      color: darkMode ? "#E88D6D" : "#C46344",
      fontWeight: 700,
      padding: "1px 0",
    },
    tooltipLabelStyle: {
      color: darkMode ? "#F2ECE4" : "#2C2621",
      fontWeight: 800,
      marginBottom: "2px",
    },
  };
}
