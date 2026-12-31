import React, { useEffect, useState } from "react";
import { ChevronDown } from "lucide-react";

export type AccordionBadgeTone = "success" | "accent" | "muted" | "warning";

interface Props {
  title: string;
  subtitle?: string;
  icon?: React.ReactNode;
  badge?: string;
  badgeTone?: AccordionBadgeTone;
  compact?: boolean;
  defaultOpen?: boolean;
  open?: boolean;
  forceOpen?: boolean;
  keepMounted?: boolean;
  dataTourId?: string;
  onToggle?: (nextOpen: boolean) => void;
  children: React.ReactNode;
}

const BADGE_CLASSES: Record<AccordionBadgeTone, string> = {
  success:
    "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800",
  accent:
    "bg-[var(--wasat-accent-soft)] text-[#C46344] border-[#D97757]/30 dark:text-[#E88D6D] dark:border-[#E88D6D]/30",
  warning:
    "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800",
  muted:
    "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] border-[var(--wasat-border)]",
};

export const SettingsAccordionItem: React.FC<Props> = ({
  title,
  subtitle,
  icon,
  badge,
  badgeTone = "muted",
  compact = false,
  defaultOpen = false,
  open,
  forceOpen = false,
  keepMounted = false,
  dataTourId,
  onToggle,
  children,
}) => {
  const [internalOpen, setInternalOpen] = useState(defaultOpen);
  const isOpen = forceOpen || (open !== undefined ? open : internalOpen);
  const [preloadReady, setPreloadReady] = useState(defaultOpen || forceOpen);

  useEffect(() => {
    if (forceOpen && open === undefined) {
      setInternalOpen(true);
    }
  }, [forceOpen, open]);

  useEffect(() => {
    if (isOpen) {
      setPreloadReady(true);
      return;
    }
    if (!keepMounted || preloadReady) return;
    const timer = window.setTimeout(() => setPreloadReady(true), 950);
    return () => window.clearTimeout(timer);
  }, [isOpen, keepMounted, preloadReady]);

  const handleToggle = () => {
    const next = !isOpen;
    if (open === undefined) setInternalOpen(next);
    onToggle?.(next);
  };

  return (
    <div
      data-tour-id={dataTourId}
      className={`rounded-xl border border-[var(--wasat-border)] overflow-hidden transition-colors ${
        compact ? "bg-[var(--wasat-surface)]" : "bg-[var(--wasat-surface)]/75"
      }`}
    >
      <button
        type="button"
        onClick={handleToggle}
        aria-expanded={isOpen}
        className={`w-full flex items-center justify-between gap-3 text-left hover:bg-[var(--wasat-surface-muted)]/60 transition-colors focus:outline-none ${
          compact ? "px-3 py-2.5" : "px-3.5 py-3"
        }`}
      >
        <div className="flex items-center gap-2.5 min-w-0">
          {icon && <span className="shrink-0">{icon}</span>}
          <div className="min-w-0">
            <div className={`text-xs text-[var(--wasat-text)] truncate ${compact ? "font-bold" : "font-extrabold"}`}>
              {title}
            </div>
            {subtitle && (
              <div className="text-[11px] text-[var(--wasat-text-muted)] truncate">
                {subtitle}
              </div>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {badge && (
            <span
              className={`font-semibold rounded-full border max-w-[200px] truncate ${
                compact ? "text-[10px] px-2 py-0.5" : "text-[11px] px-2.5 py-0.5"
              } ${BADGE_CLASSES[badgeTone]}`}
            >
              {badge}
            </span>
          )}
          <ChevronDown
            className={`${compact ? "w-3.5 h-3.5" : "w-4 h-4"} text-[var(--wasat-text-muted)] transition-transform duration-200 ${
              isOpen ? "rotate-180 text-[#D97757] dark:text-[#E88D6D]" : ""
            }`}
          />
        </div>
      </button>

      {(isOpen || (keepMounted && preloadReady)) && (
        <div
          aria-hidden={!isOpen}
          className={
            isOpen
              ? `border-t border-dashed border-[var(--wasat-border)] ${
                  compact
                    ? "px-3.5 py-3 bg-[var(--wasat-surface-muted)]/25"
                    : "px-4 py-4 bg-[var(--wasat-surface-muted)]/35"
                }`
              : "h-0 overflow-hidden invisible pointer-events-none select-none"
          }
        >
          {children}
        </div>
      )}
    </div>
  );
};
