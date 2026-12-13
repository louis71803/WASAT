import React, { useState, useEffect } from "react";
import { Info, BookOpen } from "lucide-react";

interface DismissibleNoticeBannerProps {
  storageKey: string;
  title?: string;
  description: string;
  icon?: React.ReactNode;
  bannerClassName?: string;
}

export const DismissibleNoticeBanner: React.FC<DismissibleNoticeBannerProps> = ({
  storageKey,
  title,
  description,
  icon,
  bannerClassName,
}) => {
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

  if (dismissed) {
    return (
      <div className="flex justify-end">
        <button
          type="button"
          onClick={() => setDismissed(false)}
          className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 py-1 px-2.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition"
        >
          <BookOpen className="w-3.5 h-3.5" />
          <span>📖 設定指引</span>
        </button>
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
      <div className="flex items-start gap-2.5 leading-relaxed">
        {icon || <Info className="w-4 h-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />}
        <div className="space-y-1">
          {title && <p className="font-extrabold">{title}</p>}
          <p className="text-[11px] opacity-90">{description}</p>
        </div>
      </div>
      <div className="shrink-0 self-end sm:self-start pt-0.5">
        <label className="inline-flex items-center gap-1.5 text-[11px] font-bold cursor-pointer select-none text-slate-600 dark:text-slate-300 hover:opacity-80">
          <input
            type="checkbox"
            checked={dismissed}
            onChange={(e) => setDismissed(e.target.checked)}
            className="w-3.5 h-3.5 rounded text-indigo-600 cursor-pointer"
          />
          <span>我已完成設定（隱藏提示）</span>
        </label>
      </div>
    </div>
  );
};
