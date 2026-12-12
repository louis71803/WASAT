import React, { useMemo, useState } from "react";
import type { HeatmapDayCell } from "@/api/habits";
import { useAppStore } from "@/stores/useAppStore";

interface Props {
  cells: HeatmapDayCell[];
  accentColor?: string;
}

const MONTH_NAMES = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

const CELL_SIZE = 12;
const CELL_GAP = 3;
const STEP = CELL_SIZE + CELL_GAP;
const LEFT_PAD = 32;
const TOP_PAD = 22;

function hexToRgba(hex: string, alpha: number): string {
  const clean = hex.replace("#", "").trim();
  if (clean.length !== 6) return `rgba(34, 197, 94, ${alpha})`;
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

export const HabitHeatmap: React.FC<Props> = ({
  cells,
  accentColor = "#22C55E",
}) => {
  const { darkMode } = useAppStore();
  const [hovered, setHovered] = useState<{
    cell: HeatmapDayCell;
    x: number;
    y: number;
  } | null>(null);

  const { weeks, monthLabels } = useMemo(() => {
    if (cells.length === 0) {
      return { weeks: [] as (HeatmapDayCell | null)[][], monthLabels: [] as { col: number; label: string }[] };
    }

    const firstParts = cells[0].date.split("-").map(Number);
    const firstDate = new Date(firstParts[0], firstParts[1] - 1, firstParts[2]);
    const startWeekday = firstDate.getDay(); // 0 = Sun .. 6 = Sat

    const padded: (HeatmapDayCell | null)[] = [
      ...Array.from({ length: startWeekday }, () => null),
      ...cells,
    ];
    while (padded.length % 7 !== 0) {
      padded.push(null);
    }

    const cols: (HeatmapDayCell | null)[][] = [];
    for (let i = 0; i < padded.length; i += 7) {
      cols.push(padded.slice(i, i + 7));
    }

    const labels: { col: number; label: string }[] = [];
    let lastMonth = -1;
    cols.forEach((col, colIdx) => {
      const firstValid = col.find((c) => c !== null);
      if (!firstValid) return;
      const m = Number(firstValid.date.slice(5, 7)) - 1;
      if (m !== lastMonth && (colIdx === 0 || colIdx - (labels[labels.length - 1]?.col ?? -4) >= 3)) {
        labels.push({ col: colIdx, label: MONTH_NAMES[m] ?? "" });
        lastMonth = m;
      }
    });

    return { weeks: cols, monthLabels: labels };
  }, [cells]);

  const getLevelFill = (level: number): string => {
    if (level <= 0) {
      return darkMode ? "#1E293B" : "#EBEDF0";
    }
    const alphas = darkMode ? [0, 0.35, 0.58, 0.8, 1.0] : [0, 0.28, 0.52, 0.76, 1.0];
    return hexToRgba(accentColor, alphas[Math.min(4, level)] ?? 1.0);
  };

  const svgWidth = Math.max(LEFT_PAD + weeks.length * STEP + 12, 720);
  const svgHeight = TOP_PAD + 7 * STEP + 8;

  return (
    <div className="relative space-y-3">
      <div className="overflow-x-auto pb-2">
        <svg
          width={svgWidth}
          height={svgHeight}
          className="select-none block"
          role="img"
          aria-label="GitHub style habit contribution heatmap"
        >
          {/* Top Month Labels */}
          {monthLabels.map((m) => (
            <text
              key={`${m.col}-${m.label}`}
              x={LEFT_PAD + m.col * STEP}
              y={14}
              className="fill-slate-400 dark:fill-slate-500 text-[10px] font-mono"
            >
              {m.label}
            </text>
          ))}

          {/* Left Weekday Labels (Mon=1, Wed=3, Fri=5) */}
          {[
            { row: 1, text: "Mon" },
            { row: 3, text: "Wed" },
            { row: 5, text: "Fri" },
          ].map((wd) => (
            <text
              key={wd.text}
              x={0}
              y={TOP_PAD + wd.row * STEP + 9}
              className="fill-slate-400 dark:fill-slate-500 text-[10px] font-mono"
            >
              {wd.text}
            </text>
          ))}

          {/* Contribution Grid (7 rows x N weeks) */}
          {weeks.map((week, colIdx) =>
            week.map((cell, rowIdx) => {
              if (!cell) return null;
              const cx = LEFT_PAD + colIdx * STEP;
              const cy = TOP_PAD + rowIdx * STEP;
              return (
                <rect
                  key={cell.date}
                  x={cx}
                  y={cy}
                  width={CELL_SIZE}
                  height={CELL_SIZE}
                  rx={2.5}
                  ry={2.5}
                  fill={getLevelFill(cell.level)}
                  className="transition-opacity hover:stroke-slate-900 dark:hover:stroke-white hover:stroke-1 cursor-pointer"
                  onMouseEnter={() => setHovered({ cell, x: cx, y: cy })}
                  onMouseLeave={() => setHovered(null)}
                />
              );
            })
          )}
        </svg>
      </div>

      {/* Hover Tooltip */}
      {hovered && (
        <div className="p-2.5 rounded-xl bg-slate-900/95 dark:bg-slate-800/95 text-white text-xs shadow-lg border border-slate-700 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 font-mono font-bold">
            <span>{hovered.cell.date}</span>
            <span className="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
              總計 {hovered.cell.count}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-300">
            {hovered.cell.details.length === 0 ? (
              <span>當日尚無打卡紀錄</span>
            ) : (
              hovered.cell.details.map((d) => (
                <span
                  key={d.habit_id}
                  className="px-2 py-0.5 rounded-md bg-slate-800 dark:bg-slate-900 border border-slate-700"
                >
                  {d.icon} {d.habit_name}: {d.count} {d.unit}
                </span>
              ))
            )}
          </div>
        </div>
      )}

      {/* Bottom Legend: Less □□□□□ More */}
      <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400 font-mono">
        <span>滑鼠移上方格可檢視當日打卡明細</span>
        <div className="flex items-center gap-1.5">
          <span>Less</span>
          {[0, 1, 2, 3, 4].map((lvl) => (
            <span
              key={lvl}
              className="w-3 h-3 rounded-[2.5px] inline-block border border-black/5 dark:border-white/5"
              style={{ backgroundColor: getLevelFill(lvl) }}
            />
          ))}
          <span>More</span>
        </div>
      </div>
    </div>
  );
};
