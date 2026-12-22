import React, { useEffect, useState } from "react";
import { Sparkles, X, Check } from "lucide-react";
import { useCubicStore } from "@/stores/useCubicStore";
import { useAppStore } from "@/stores/useAppStore";
import { notificationsApi } from "@/api/notifications";

export const ProactiveToast: React.FC = () => {
  const { featureProactiveEnabled } = useAppStore();
  const {
    state,
    lastNotifyAt,
    dismissedNotifyTimestamp,
    dismissNotify,
    notifyPayload,
    setUnreadCount,
  } = useCubicStore();
  const [visible, setVisible] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const allowDisplay = featureProactiveEnabled || notifyPayload.level === "reminder";
  const isFresh = lastNotifyAt > 0 && lastNotifyAt > dismissedNotifyTimestamp;

  useEffect(() => {
    if (!allowDisplay || state !== "AGENT_NOTIFY" || !isFresh) {
      setVisible(false);
      return;
    }
    setVisible(true);
    const timer = window.setTimeout(() => {
      setVisible(false);
      dismissNotify(lastNotifyAt);
    }, 15000);
    return () => clearTimeout(timer);
  }, [state, lastNotifyAt, isFresh, allowDisplay, dismissNotify]);

  const handleAck = async (ackStatus: "done" | "dismissed") => {
    setSubmitting(true);
    try {
      const nid = notifyPayload.notification_id;
      if (typeof nid === "number" && nid > 0) {
        await notificationsApi.ack(nid, ackStatus, "web");
        const listRes = await notificationsApi.list("pending", 1).catch(() => null);
        if (listRes) setUnreadCount(listRes.pending_count);
      }
    } finally {
      setSubmitting(false);
      setVisible(false);
      dismissNotify(lastNotifyAt);
    }
  };

  if (!visible || !allowDisplay || state !== "AGENT_NOTIFY") {
    return null;
  }

  return (
    <div className="fixed bottom-5 right-5 z-50 w-80 max-w-[calc(100vw-2.5rem)] rounded-2xl bg-[var(--wasat-surface)] border border-[#D97757]/35 dark:border-[#E88D6D]/35 shadow-2xl p-4 space-y-2.5 animate-in fade-in slide-in-from-bottom-4 duration-200">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-7 h-7 rounded-xl bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] flex items-center justify-center shrink-0">
            <Sparkles className="w-4 h-4" />
          </div>
          <span className="text-xs font-extrabold text-[var(--wasat-text)] truncate">
            {notifyPayload.title || "生活助理通知"}
          </span>
        </div>
        <button
          type="button"
          disabled={submitting}
          onClick={() => handleAck("dismissed")}
          title="關閉並記為沒做"
          className="p-1 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed line-clamp-3">
        {notifyPayload.message}
      </p>

      <div className="flex items-center justify-end gap-2">
        <button
          type="button"
          disabled={submitting}
          onClick={() => handleAck("dismissed")}
          className="px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 text-[11px] font-bold flex items-center gap-1 disabled:opacity-50"
        >
          <X className="w-3 h-3" />
          <span>沒做</span>
        </button>
        <button
          type="button"
          disabled={submitting}
          onClick={() => handleAck("done")}
          className="px-3 py-1.5 rounded-xl bg-[#4F8A6E] hover:bg-[#43785F] dark:bg-[#6EB08F] dark:hover:bg-[#5E9E7E] text-white text-[11px] font-bold flex items-center gap-1 shadow-sm disabled:opacity-50"
        >
          <Check className="w-3 h-3" />
          <span>做了</span>
        </button>
      </div>
    </div>
  );
};
