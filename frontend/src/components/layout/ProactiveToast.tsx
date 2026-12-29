import React, { useEffect, useState } from "react";
import { Check, Sparkles, X } from "lucide-react";
import { notificationsApi } from "@/api/notifications";
import { BreakCompanionToast } from "@/components/layout/BreakCompanionToast";
import { useAppStore } from "@/stores/useAppStore";
import { useCubicStore } from "@/stores/useCubicStore";

export const ProactiveToast: React.FC = () => {
  const { featureProactiveEnabled } = useAppStore();
  const {
    activeNotify,
    notifyKey,
    dismissedNotifyKey,
    lastNotifyAt,
    dismissNotify,
    setUnreadCount,
  } = useCubicStore();
  const [visible, setVisible] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [fullContent, setFullContent] = useState<{
    key: string;
    title: string;
    message: string;
  } | null>(null);

  const allowDisplay = Boolean(
    activeNotify &&
      (featureProactiveEnabled ||
        activeNotify.level === "reminder" ||
        activeNotify.level === "info")
  );
  const isFresh = Boolean(activeNotify && notifyKey && notifyKey !== dismissedNotifyKey);

  useEffect(() => {
    if (!allowDisplay || !isFresh || !activeNotify) {
      setVisible(false);
      return;
    }
    setVisible(true);
    const currentKey = notifyKey;
    const currentTs = lastNotifyAt;
    const nid = activeNotify.notification_id;

    if (typeof nid === "number" && nid > 0) {
      void notificationsApi
        .list("pending", 15)
        .then((res) => {
          setUnreadCount(res.pending_count);
          const matched = res.items.find((item) => item.id === nid);
          if (matched) {
            setFullContent({
              key: currentKey,
              title: matched.title,
              message: matched.message.replace(/\s*\|\|\|\s*/g, "\n"),
            });
          }
        })
        .catch(() => null);
    }

    const timer = window.setTimeout(() => {
      setVisible(false);
      dismissNotify(currentTs, currentKey);
    }, 15000);
    return () => window.clearTimeout(timer);
  }, [activeNotify, allowDisplay, dismissNotify, isFresh, lastNotifyAt, notifyKey, setUnreadCount]);

  const handleAck = async (ackStatus: "done" | "dismissed") => {
    if (!activeNotify) return;
    setSubmitting(true);
    const currentKey = notifyKey;
    const currentTs = lastNotifyAt;
    try {
      const nid = activeNotify.notification_id;
      if (typeof nid === "number" && nid > 0) {
        await notificationsApi.ack(nid, ackStatus, "web");
        const listRes = await notificationsApi.list("pending", 1).catch(() => null);
        if (listRes) setUnreadCount(listRes.pending_count);
      }
    } finally {
      setSubmitting(false);
      setVisible(false);
      dismissNotify(currentTs, currentKey);
    }
  };

  const showNotifyCard = visible && allowDisplay && isFresh && activeNotify !== null;
  const displayTitle =
    (fullContent?.key === notifyKey ? fullContent.title : activeNotify?.title) ||
    "生活助理通知";
  const displayMessage =
    (fullContent?.key === notifyKey ? fullContent.message : activeNotify?.message) || "";
  const isActionableNotification =
    typeof activeNotify?.notification_id === "number" && activeNotify.notification_id > 0;

  return (
    <div className="fixed bottom-5 right-5 z-[45] flex flex-col items-end gap-2.5 pointer-events-none">
      <div className="pointer-events-auto">
        <BreakCompanionToast />
      </div>

      {showNotifyCard && (
        <div
          role="status"
          aria-live="polite"
          className="pointer-events-auto w-80 max-w-[calc(100vw-2.5rem)] rounded-2xl bg-[var(--wasat-surface)] border border-[#D97757]/35 dark:border-[#E88D6D]/35 shadow-2xl p-4 space-y-2.5 animate-in fade-in slide-in-from-bottom-4 duration-200"
        >
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <div className="w-7 h-7 rounded-xl bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] flex items-center justify-center shrink-0">
                <Sparkles className="w-4 h-4" />
              </div>
              <span className="text-xs font-extrabold text-[var(--wasat-text)] truncate">
                {displayTitle}
              </span>
            </div>
            <button
              type="button"
              disabled={submitting}
              onClick={() =>
                isActionableNotification
                  ? void handleAck("dismissed")
                  : dismissNotify(lastNotifyAt, notifyKey)
              }
              title={isActionableNotification ? "關閉並記為沒做" : "關閉提示"}
              className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>

          <p className="text-xs text-[var(--wasat-text)] whitespace-pre-line leading-relaxed line-clamp-5">
            {displayMessage}
          </p>

          {isActionableNotification && (
            <div className="flex items-center justify-end gap-2">
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleAck("dismissed")}
                className="px-2.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)] text-[11px] font-bold flex items-center gap-1 disabled:opacity-50"
              >
                <X className="w-3 h-3" />
                <span>沒做</span>
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleAck("done")}
                className="px-3 py-1.5 rounded-xl bg-[#4F8A6E] hover:bg-[#43785F] dark:bg-[#6EB08F] dark:hover:bg-[#5E9E7E] text-white text-[11px] font-bold flex items-center gap-1 shadow-sm disabled:opacity-50"
              >
                <Check className="w-3 h-3" />
                <span>做了</span>
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
