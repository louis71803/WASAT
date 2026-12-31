import React, { useState } from "react";
import { Activity, Check, Clock, Droplets, Eye, Wind, X } from "lucide-react";
import { notificationsApi } from "@/api/notifications";
import { presenceApi, type BreakAction } from "@/api/presence";
import { useCubicStore } from "@/stores/useCubicStore";

function formatCountdown(sec: number): string {
  const safe = Math.max(0, Math.floor(sec));
  const mins = Math.floor(safe / 60);
  const rem = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export const BreakCompanionToast: React.FC = () => {
  const {
    state,
    breakPayload,
    dismissedBreakId,
    dismissBreakCard,
    setUnreadCount,
  } = useCubicStore();
  const [submitting, setSubmitting] = useState(false);

  if (
    state !== "BREAK_COMPANION" ||
    !breakPayload.break_id ||
    breakPayload.break_id === dismissedBreakId
  ) {
    return null;
  }

  const pct = Math.min(100, Math.max(0, breakPayload.progress_pct));

  const renderIcon = () => {
    const cls = "w-4 h-4";
    switch (breakPayload.avatar_action) {
      case "look_far":
        return <Eye className={cls} />;
      case "stretch":
        return <Activity className={cls} />;
      case "breathe":
        return <Wind className={cls} />;
      case "drink_water":
      default:
        return <Droplets className={cls} />;
    }
  };

  const handleAction = async (action: BreakAction) => {
    setSubmitting(true);
    try {
      await presenceApi.sendBreakAction(action, "web");
      const listRes = await notificationsApi.list("pending", 1).catch(() => null);
      if (listRes) setUnreadCount(listRes.pending_count);
    } finally {
      setSubmitting(false);
      dismissBreakCard(breakPayload.break_id);
    }
  };

  return (
    <div
      role="status"
      aria-live="polite"
      className="w-80 max-w-[calc(100vw-2.5rem)] rounded-2xl bg-[var(--wasat-surface)] border border-[#4F8A6E]/45 dark:border-[#6EB08F]/45 shadow-2xl p-4 space-y-3 animate-in fade-in slide-in-from-bottom-4 duration-200"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-7 h-7 rounded-xl bg-[#4F8A6E]/[0.12] text-[#4F8A6E] dark:text-[#6EB08F] flex items-center justify-center shrink-0">
            {renderIcon()}
          </div>
          <div className="min-w-0">
            <div className="text-xs font-extrabold text-[var(--wasat-text)] truncate">
              {breakPayload.title || "20-20-20 護眼微休息"}
            </div>
            <div className="text-[10px] font-mono text-[#4F8A6E] dark:text-[#6EB08F] font-bold">
              倒數 {formatCountdown(breakPayload.remaining_sec)}
            </div>
          </div>
        </div>
        <button
          type="button"
          disabled={submitting}
          onClick={() => dismissBreakCard(breakPayload.break_id)}
          title="暫時收合浮動卡（可於通知中心或 HoloCubic 繼續操作）"
          className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      <p className="text-xs text-[var(--wasat-text)] leading-relaxed">
        {breakPayload.suggestion}
      </p>

      <div className="w-full h-1.5 rounded-full bg-[var(--wasat-surface-muted)] overflow-hidden border border-[var(--wasat-border)]">
        <div
          className="h-full bg-[#4F8A6E] dark:bg-[#6EB08F] rounded-full transition-all duration-300"
          style={{ width: `${pct}%` }}
        />
      </div>

      <div className="flex items-center justify-end gap-1.5">
        <button
          type="button"
          disabled={submitting}
          onClick={() => void handleAction("skip")}
          className="px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)] text-[11px] font-bold flex items-center gap-1 disabled:opacity-50"
        >
          <X className="w-3 h-3" />
          <span>略過</span>
        </button>
        {breakPayload.can_snooze && (
          <button
            type="button"
            disabled={submitting}
            onClick={() => void handleAction("snooze")}
            className="px-2.5 py-1.5 rounded-xl border border-amber-300/80 dark:border-amber-700 text-amber-700 dark:text-amber-300 hover:bg-amber-50 dark:hover:bg-amber-950/40 text-[11px] font-bold flex items-center gap-1 disabled:opacity-50"
          >
            <Clock className="w-3 h-3" />
            <span>延後</span>
          </button>
        )}
        <button
          type="button"
          disabled={submitting}
          onClick={() => void handleAction("done")}
          className="px-3 py-1.5 rounded-xl bg-[#4F8A6E] hover:bg-[#43785F] dark:bg-[#6EB08F] dark:hover:bg-[#5E9E7E] text-white text-[11px] font-bold flex items-center gap-1 shadow-sm disabled:opacity-50"
        >
          <Check className="w-3 h-3" />
          <span>做了</span>
        </button>
      </div>
    </div>
  );
};
