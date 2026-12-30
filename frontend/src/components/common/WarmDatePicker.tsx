import React, { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Calendar, ChevronLeft, ChevronRight } from "lucide-react";

interface WarmDatePickerProps {
  value: string;
  onChange: (ymd: string) => void;
  placeholder?: string;
  allowClear?: boolean;
  compact?: boolean;
  className?: string;
}

const POPOVER_WIDTH = 264;
const POPOVER_HEIGHT = 292;
const WEEKDAYS = ["日", "一", "二", "三", "四", "五", "六"] as const;

function parseYMD(val: string): { year: number; month: number; day: number } | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(val.trim());
  if (!m) return null;
  const year = Number.parseInt(m[1], 10);
  const month = Number.parseInt(m[2], 10);
  const day = Number.parseInt(m[3], 10);
  return month >= 1 && month <= 12 && day >= 1 && day <= 31 ? { year, month, day } : null;
}

const formatYMD = (y: number, m: number, d: number): string =>
  `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;

function getTodayYMD() {
  const now = new Date();
  const year = now.getFullYear();
  const month = now.getMonth() + 1;
  const day = now.getDate();
  return { year, month, day, ymd: formatYMD(year, month, day) };
}

export const WarmDatePicker: React.FC<WarmDatePickerProps> = ({
  value, onChange, placeholder = "選擇日期", allowClear = false, compact = false, className = "",
}) => {
  const parsed = parseYMD(value);
  const today = getTodayYMD();
  const [open, setOpen] = useState(false);
  const [viewYear, setViewYear] = useState<number>(parsed?.year ?? today.year);
  const [viewMonth, setViewMonth] = useState<number>(parsed?.month ?? today.month);
  const [pos, setPos] = useState<{ left: number; top: number }>({ left: 8, top: 8 });
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const panelRef = useRef<HTMLDivElement | null>(null);

  const toggleOpen = () => {
    const rect = triggerRef.current?.getBoundingClientRect();
    if (rect) {
      const top =
        window.innerHeight - rect.bottom >= POPOVER_HEIGHT + 10
          ? rect.bottom + 6
          : Math.max(8, rect.top - POPOVER_HEIGHT - 6);
      const left = Math.min(Math.max(8, rect.left), Math.max(8, window.innerWidth - POPOVER_WIDTH - 8));
      setPos({ left, top });
    }
    setViewYear(parsed?.year ?? today.year);
    setViewMonth(parsed?.month ?? today.month);
    setOpen((prev) => !prev);
  };

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: MouseEvent) => {
      const target = e.target as Node;
      if (triggerRef.current?.contains(target) || panelRef.current?.contains(target)) return;
      setOpen(false);
    };
    const onKeyDown = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    const onResize = () => setOpen(false);
    window.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("resize", onResize);
    };
  }, [open]);

  const calendarCells = useMemo(() => {
    const firstDay = new Date(viewYear, viewMonth - 1, 1).getDay();
    const daysInMonth = new Date(viewYear, viewMonth, 0).getDate();
    const cells: Array<number | null> = [];
    for (let i = 0; i < firstDay; i += 1) cells.push(null);
    for (let d = 1; d <= daysInMonth; d += 1) cells.push(d);
    return cells;
  }, [viewYear, viewMonth]);

  const stepMonth = (delta: number) => {
    let m = viewMonth + delta;
    let y = viewYear;
    if (m < 1) { m = 12; y -= 1; } else if (m > 12) { m = 1; y += 1; }
    setViewYear(y);
    setViewMonth(m);
  };

  const label = parsed ? formatYMD(parsed.year, parsed.month, parsed.day) : placeholder;

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        onClick={toggleOpen}
        aria-haspopup="dialog"
        aria-expanded={open}
        className={`flex items-center justify-between gap-2 ${
          compact ? "px-2.5 py-1" : "px-2.5 py-1.5"
        } rounded-xl border border-[#E5DDD0] dark:border-[#3A342E] bg-[#F7F3EB] dark:bg-[#2A2622] hover:border-[#D97757]/55 text-xs text-[var(--wasat-text)] transition-colors ${className}`}
      >
        <span className="flex items-center gap-1.5 min-w-0 truncate font-mono">
          <Calendar className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
          <span className={parsed ? "truncate" : "truncate font-sans text-[var(--wasat-text-muted)]"}>{label}</span>
        </span>
      </button>

      {open && typeof document !== "undefined" && createPortal(
        <div
          ref={panelRef}
          role="dialog"
          aria-label="選擇日期"
          style={{ left: pos.left, top: pos.top, width: POPOVER_WIDTH }}
          className="fixed z-[72] rounded-2xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#FFFDF9]/98 dark:bg-[#211E1B]/98 backdrop-blur-sm shadow-xl p-3 space-y-2 text-xs text-[var(--wasat-text)]"
        >
          <div className="flex items-center justify-between px-0.5">
            <button type="button" onClick={() => stepMonth(-1)} aria-label="上個月" className="p-1 rounded-lg hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="font-extrabold tracking-wide">{viewYear} 年 {viewMonth} 月</span>
            <button type="button" onClick={() => stepMonth(1)} aria-label="下個月" className="p-1 rounded-lg hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
          <div className="grid grid-cols-7 gap-0.5 text-center text-[10px] font-bold text-[var(--wasat-text-muted)]">
            {WEEKDAYS.map((w) => <div key={w} className="py-1">{w}</div>)}
          </div>
          <div className="grid grid-cols-7 gap-0.5 text-center">
            {calendarCells.map((day, idx) => {
              if (day === null) return <div key={`empty-${idx}`} className="h-7" />;
              const isSelected = parsed?.year === viewYear && parsed.month === viewMonth && parsed.day === day;
              const isToday = today.year === viewYear && today.month === viewMonth && today.day === day;
              return (
                <button
                  key={day}
                  type="button"
                  onClick={() => { onChange(formatYMD(viewYear, viewMonth, day)); setOpen(false); }}
                  className={`h-7 w-7 mx-auto rounded-full text-[11px] font-medium flex items-center justify-center transition-all ${
                    isSelected
                      ? "bg-[#D97757] dark:bg-[#E88D6D] text-white font-bold shadow-sm"
                      : isToday
                      ? "ring-1 ring-[#4F8A6E]/60 text-[#4F8A6E] dark:text-[#6EB08F] font-bold hover:bg-[#F3ECE1] dark:hover:bg-[#332D28]"
                      : "hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] text-[var(--wasat-text)]"
                  }`}
                >
                  {day}
                </button>
              );
            })}
          </div>
          <div className="flex items-center justify-between pt-1.5 border-t border-[#EAE1D3] dark:border-[#342F2A] text-[11px]">
            {allowClear ? (
              <button type="button" onClick={() => { onChange(""); setOpen(false); }} className="px-2 py-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28]">
                清除
              </button>
            ) : (
              <span />
            )}
            <button type="button" onClick={() => { onChange(today.ymd); setOpen(false); }} className="px-2 py-1 rounded-lg font-bold text-[#D97757] dark:text-[#E88D6D] hover:bg-[var(--wasat-accent-soft)]">
              今天
            </button>
          </div>
        </div>,
        document.body
      )}
    </>
  );
};
