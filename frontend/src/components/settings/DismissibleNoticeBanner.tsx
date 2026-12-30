import React, { useState, useEffect } from "react";
import { Info, BookOpen } from "lucide-react";

export function useDismissibleNotice(storageKey: string) {
  const [dismissed, setDismissed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(`notice_dismissed_${storageKey}`) === "true";
    } catch {
      return false;
    }
  });

  useEffect(() => {
    try {
      if (dismissed) {
        localStorage.setItem(`notice_dismissed_${storageKey}`, "true");
      } else {
        localStorage.removeItem(`notice_dismissed_${storageKey}`);
      }
    } catch {
      // localStorage unavailable or restricted
    }
  }, [dismissed, storageKey]);

  return [dismissed, setDismissed] as const;
}

interface FooterTriggersProps {
  onOpenGuide: () => void;
  onReopenNotice: () => void;
  guideLabel?: string;
  reopenLabel?: string;
}

export const NoticeFooterTriggers: React.FC<FooterTriggersProps> = ({
  onOpenGuide,
  onReopenNotice,
  guideLabel = "查看完整設定教學",
  reopenLabel = "設定指引",
}) => (
  <div className="inline-flex flex-wrap items-center gap-1.5">
    <button
      type="button"
      onClick={onOpenGuide}
      className="inline-flex items-center gap-1 text-[11px] font-bold text-[#D97757] dark:text-[#E88D6D] hover:underline py-1 px-2 rounded-lg hover:bg-[var(--wasat-accent-soft)] transition-colors"
    >
      <BookOpen className="w-3.5 h-3.5 shrink-0" />
      <span>{guideLabel}</span>
    </button>
    <button
      type="button"
      onClick={onReopenNotice}
      className="inline-flex items-center gap-1 text-[11px] font-semibold text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] py-1 px-2 rounded-lg hover:bg-[var(--wasat-surface-muted)] transition-colors"
    >
      <Info className="w-3.5 h-3.5 shrink-0" />
      <span>{reopenLabel}</span>
    </button>
  </div>
);

interface DismissibleNoticeBannerProps {
  storageKey: string;
  title?: string;
  description: string;
  reopenLabel?: string;
  dismissLabel?: string;
  icon?: React.ReactNode;
  bannerClassName?: string;
  dismissed?: boolean;
  onDismissedChange?: (next: boolean) => void;
  hideWhenDismissed?: boolean;
  guideButton?: {
    label?: string;
    onOpen: () => void;
  };
  children?: React.ReactNode;
}

export const DismissibleNoticeBanner: React.FC<DismissibleNoticeBannerProps> = ({
  storageKey,
  title,
  description,
  reopenLabel = "設定指引",
  dismissLabel = "我已完成設定（隱藏提示）",
  icon,
  bannerClassName,
  dismissed: controlledDismissed,
  onDismissedChange,
  hideWhenDismissed = false,
  guideButton,
  children,
}) => {
  const [internalDismissed, setInternalDismissed] = useDismissibleNotice(storageKey);
  const isControlled = controlledDismissed !== undefined;
  const dismissed = isControlled ? controlledDismissed : internalDismissed;

  const setDismissed = (next: boolean) => {
    if (!isControlled) setInternalDismissed(next);
    onDismissedChange?.(next);
  };

  if (dismissed) {
    if (hideWhenDismissed) return null;
    return (
      <div className="flex flex-wrap items-center justify-end gap-2">
        {guideButton ? (
          <NoticeFooterTriggers
            onOpenGuide={guideButton.onOpen}
            onReopenNotice={() => setDismissed(false)}
            guideLabel={guideButton.label || "查看完整設定教學"}
            reopenLabel={reopenLabel}
          />
        ) : (
          <button
            type="button"
            onClick={() => setDismissed(false)}
            className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 hover:text-[#D97757] dark:hover:text-[#E88D6D] py-1 px-2.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <Info className="w-3.5 h-3.5" />
            <span>{reopenLabel}</span>
          </button>
        )}
      </div>
    );
  }

  return (
    <div
      className={
        bannerClassName ||
        "p-3 rounded-xl bg-amber-50/90 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/70 text-amber-800 dark:text-amber-200 text-xs flex flex-col sm:flex-row sm:items-start justify-between gap-3"
      }
    >
      <div className="flex items-start gap-2.5 leading-relaxed min-w-0">
        {icon || <Info className="w-4 h-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />}
        <div className="space-y-1.5 min-w-0">
          {title && <p className="font-extrabold">{title}</p>}
          <p className="text-[11px] opacity-90">{description}</p>
          {children}
        </div>
      </div>
      <div className="shrink-0 flex flex-col items-end gap-2 pt-0.5">
        {guideButton && (
          <button
            type="button"
            onClick={guideButton.onOpen}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[var(--wasat-surface)] border border-[#D97757]/40 text-[#C46344] dark:text-[#E88D6D] hover:bg-[var(--wasat-accent-soft)] text-[11px] font-bold transition-colors"
          >
            <BookOpen className="w-3.5 h-3.5 shrink-0" />
            <span>{guideButton.label || "查看完整設定教學"}</span>
          </button>
        )}
        <label className="inline-flex items-center gap-1.5 text-[11px] font-bold cursor-pointer select-none text-slate-600 dark:text-slate-300 hover:opacity-80">
          <input
            type="checkbox"
            checked={dismissed}
            onChange={(e) => setDismissed(e.target.checked)}
            className="w-3.5 h-3.5 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer"
          />
          <span>{dismissLabel}</span>
        </label>
      </div>
    </div>
  );
};
