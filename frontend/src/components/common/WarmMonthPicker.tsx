import React, { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Calendar, ChevronLeft, ChevronRight } from "lucide-react";

interface WarmMonthPickerProps {
  value: string;
  onChange: (ym: string) => void;
  placeholder?: string;
  allowClear?: boolean;
  className?: string;
}

const POPOVER_WIDTH = 244;
const POPOVER_HEIGHT = 236;
const MONTHS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] as const;

function parseYM(val: string): { year: number; month: number } | null {
  const m = /^(\d{4})-(\d{2})$/.exec(val.trim());
  if (!m) return null;
  const year = Number.parseInt(m[1], 10);
  const month = Number.parseInt(m[2], 10);
  return month >= 1 && month <= 12 ? { year, month } : null;
}

function getCurrentYM(): { year: number; month: number; ym: string } {
  const now = new Date();
  const year = now.getFullYear();
  const month = now.getMonth() + 1;
  return { year, month, ym: `${year}-${String(month).padStart(2, "0")}` };
}

export const WarmMonthPicker: React.FC<WarmMonthPickerProps> = ({
  value, onChange, placeholder = "全部月份", allowClear = true, className = "",
}) => {
  const [open, setOpen] = useState(false);
  const parsed = parseYM(value);
  const today = getCurrentYM();
  const [viewYear, setViewYear] = useState<number>(parsed?.year ?? today.year);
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

  const label = parsed ? `${parsed.year} 年 ${parsed.month} 月` : placeholder;

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        onClick={toggleOpen}
        aria-haspopup="dialog"
        aria-expanded={open}
        className={`flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-xl border border-[#E5DDD0] dark:border-[#3A342E] bg-[#F7F3EB] dark:bg-[#2A2622] hover:border-[#D97757]/55 text-xs text-[var(--wasat-text)] transition-colors ${className}`}
      >
        <span className="flex items-center gap-1.5 min-w-0 truncate font-medium">
          <Calendar className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
          <span className={parsed ? "truncate" : "truncate text-[var(--wasat-text-muted)]"}>{label}</span>
        </span>
      </button>

      {open && typeof document !== "undefined" && createPortal(
        <div
          ref={panelRef}
          role="dialog"
          aria-label="選擇月份"
          style={{ left: pos.left, top: pos.top, width: POPOVER_WIDTH }}
          className="fixed z-[72] rounded-2xl border border-[#E5DDD0] dark:border-[#342F2A] bg-[#FFFDF9]/95 dark:bg-[#211E1B]/95 backdrop-blur-xl shadow-xl p-3 space-y-2.5 text-xs text-[var(--wasat-text)]"
        >
          <div className="flex items-center justify-between px-0.5">
            <button type="button" onClick={() => setViewYear((y) => y - 1)} aria-label="上一年" className="p-1 rounded-lg hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="font-extrabold tracking-wide">{viewYear} 年</span>
            <button type="button" onClick={() => setViewYear((y) => y + 1)} aria-label="下一年" className="p-1 rounded-lg hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]">
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
          <div className="grid grid-cols-4 gap-1.5">
            {MONTHS.map((m) => {
              const isSelected = parsed?.year === viewYear && parsed.month === m;
              const isCurrent = today.year === viewYear && today.month === m;
              return (
                <button
                  key={m}
                  type="button"
                  onClick={() => { onChange(`${viewYear}-${String(m).padStart(2, "0")}`); setOpen(false); }}
                  className={`py-2 rounded-xl text-[11px] font-semibold transition-all ${
                    isSelected
                      ? "bg-[#D97757] dark:bg-[#E88D6D] text-white shadow-sm"
                      : isCurrent
                      ? "ring-1 ring-[#4F8A6E]/60 text-[#4F8A6E] dark:text-[#6EB08F] hover:bg-[#F3ECE1] dark:hover:bg-[#332D28]"
                      : "hover:bg-[#F3ECE1] dark:hover:bg-[#332D28] text-[var(--wasat-text)]"
                  }`}
                >
                  {m} 月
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
            <button type="button" onClick={() => { onChange(today.ym); setOpen(false); }} className="px-2 py-1 rounded-lg font-bold text-[#D97757] dark:text-[#E88D6D] hover:bg-[var(--wasat-accent-soft)]">
              本月
            </button>
          </div>
        </div>,
        document.body
      )}
    </>
  );
};
