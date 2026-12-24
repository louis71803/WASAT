import React, { useState } from "react";
import { ChevronDown } from "lucide-react";

export type AccordionBadgeTone = "success" | "accent" | "muted" | "warning";

interface Props {
  title: string;
  subtitle?: string;
  icon?: React.ReactNode;
  badge?: string;
  badgeTone?: AccordionBadgeTone;
  defaultOpen?: boolean;
  open?: boolean;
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
  defaultOpen = false,
  open,
  onToggle,
  children,
}) => {
  const [internalOpen, setInternalOpen] = useState(defaultOpen);
  const isOpen = open !== undefined ? open : internalOpen;

  const handleToggle = () => {
    const next = !isOpen;
    if (open === undefined) setInternalOpen(next);
    onToggle?.(next);
  };

  return (
    <div className="rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/75 overflow-hidden transition-colors">
      <button
        type="button"
        onClick={handleToggle}
        aria-expanded={isOpen}
        className="w-full px-3.5 py-3 flex items-center justify-between gap-3 text-left hover:bg-[var(--wasat-surface-muted)]/60 transition-colors focus:outline-none"
      >
        <div className="flex items-center gap-2.5 min-w-0">
          {icon && <span className="shrink-0">{icon}</span>}
          <div className="min-w-0">
            <div className="text-xs font-extrabold text-[var(--wasat-text)] truncate">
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
              className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border max-w-[200px] truncate ${BADGE_CLASSES[badgeTone]}`}
            >
              {badge}
            </span>
          )}
          <ChevronDown
            className={`w-4 h-4 text-[var(--wasat-text-muted)] transition-transform duration-200 ${
              isOpen ? "rotate-180 text-[#D97757] dark:text-[#E88D6D]" : ""
            }`}
          />
        </div>
      </button>

      {isOpen && (
        <div className="px-4 py-4 border-t border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35">
          {children}
        </div>
      )}
    </div>
  );
};
