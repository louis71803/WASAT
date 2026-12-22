import React, { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Bell, Check, X, RefreshCw, Sparkles, Clock } from "lucide-react";
import {
  notificationsApi,
  type NotificationItem,
  type NotificationStatsResponse,
} from "@/api/notifications";
import { useCubicStore } from "@/stores/useCubicStore";

interface Props {
  open: boolean;
  onClose: () => void;
}

const SOURCE_LABELS: Record<string, string> = {
  proactive: "陪伴提醒",
  reminder: "排程到點",
  monthly_report: "月度報表",
  break: "微休息提醒",
  system: "系統通知",
};

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  pending: { label: "待處理", cls: "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800" },
  done: { label: "✓ 做了", cls: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800" },
  dismissed: { label: "✕ 沒做", cls: "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700" },
  expired: { label: "已逾時", cls: "bg-rose-50 text-rose-600 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800" },
};

function formatTimeShort(iso: string): string {
  try {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso.slice(0, 16);
    const mm = String(dt.getMonth() + 1).padStart(2, "0");
    const dd = String(dt.getDate()).padStart(2, "0");
    const hh = String(dt.getHours()).padStart(2, "0");
    const mi = String(dt.getMinutes()).padStart(2, "0");
    return `${mm}/${dd} ${hh}:${mi}`;
  } catch {
    return iso.slice(0, 16);
  }
}

export const NotificationDrawer: React.FC<Props> = ({ open, onClose }) => {
  const { setUnreadCount, lastNotifyAt } = useCubicStore();
  const [filter, setFilter] = useState<"pending" | "all">("pending");
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [stats, setStats] = useState<NotificationStatsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [listRes, statsRes] = await Promise.all([
        notificationsApi.list(filter, 30),
        notificationsApi.getStats(30),
      ]);
      setItems(listRes.items);
      setUnreadCount(listRes.pending_count);
      setStats(statsRes);
    } catch {
      // ignore transient network failure
    } finally {
      setLoading(false);
    }
  }, [filter, setUnreadCount]);

  useEffect(() => {
    if (open) {
      loadData();
    }
  }, [open, loadData, lastNotifyAt]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  const handleAck = async (id: number, status: "done" | "dismissed") => {
    setBusyId(id);
    try {
      await notificationsApi.ack(id, status, "web");
      await loadData();
    } finally {
      setBusyId(null);
    }
  };

  if (!open) return null;

  const ratePct = stats ? Math.round(stats.completion_rate * 100) : 0;

  return createPortal(
    <div
      className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-[1px] flex justify-end"
      onClick={onClose}
    >
      <aside
        onClick={(e) => e.stopPropagation()}
        className="relative z-10 bg-[var(--wasat-surface)] text-[var(--wasat-text)] shadow-2xl h-full w-full max-w-md border-l border-[var(--wasat-border)] flex flex-col"
      >
        {/* Header */}
        <div className="px-4 py-3.5 border-b border-[var(--wasat-border)] flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bell className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <h2 className="text-sm font-extrabold text-[var(--wasat-text)]">
              通知中心
            </h2>
            {stats && (
              <span
                title="近 30 天已結案通知之完成率 (done / (done + dismissed + expired))"
                className="text-[10px] px-2 py-0.5 rounded-full font-bold bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] border border-[#D97757]/25 dark:border-[#E88D6D]/30"
              >
                30天履約率 {ratePct}%
              </span>
            )}
          </div>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={loadData}
              disabled={loading}
              title="重新整理"
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            </button>
            <button
              type="button"
              onClick={onClose}
              title="關閉"
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Filter Tabs */}
        <div className="px-4 py-2.5 border-b border-[var(--wasat-border)] flex items-center justify-between gap-2">
          <div className="inline-flex p-1 rounded-xl bg-[var(--wasat-surface-muted)] text-xs font-bold">
            <button
              type="button"
              onClick={() => setFilter("pending")}
              className={`px-3 py-1 rounded-lg transition-all ${
                filter === "pending"
                  ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              待處理
            </button>
            <button
              type="button"
              onClick={() => setFilter("all")}
              className={`px-3 py-1 rounded-lg transition-all ${
                filter === "all"
                  ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              全部
            </button>
          </div>
          {stats && (
            <span className="text-[11px] text-slate-400 font-mono">
              做了 {stats.done} · 沒做 {stats.dismissed} · 逾時 {stats.expired}
            </span>
          )}
        </div>

        {/* Notification List */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {items.length === 0 ? (
            <div className="h-48 flex flex-col items-center justify-center text-center text-[var(--wasat-text-muted)] space-y-2">
              <Sparkles className="w-7 h-7 text-[#D97757]/60 dark:text-[#E88D6D]/60" />
              <p className="text-xs font-semibold">
                {filter === "pending" ? "目前沒有待處理通知 ✨" : "尚無歷史通知紀錄"}
              </p>
            </div>
          ) : (
            items.map((item) => {
              const badge = STATUS_BADGE[item.status] ?? STATUS_BADGE.pending;
              const isPending = item.status === "pending";
              const isBusy = busyId === item.id;
              return (
                <div
                  key={item.id}
                  className="p-3.5 rounded-2xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/75 space-y-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D]">
                          {SOURCE_LABELS[item.source_type] ?? item.source_type}
                        </span>
                        <span className="text-xs font-extrabold text-[var(--wasat-text)] truncate">
                          {item.title}
                        </span>
                      </div>
                      <div className="flex items-center gap-1 text-[10px] text-slate-400 mt-0.5 font-mono">
                        <Clock className="w-3 h-3" />
                        <span>{formatTimeShort(item.created_at)}</span>
                        {item.ack_channel && <span>· {item.ack_channel}</span>}
                      </div>
                    </div>
                    <span
                      className={`text-[10px] px-2 py-0.5 rounded-full font-bold border shrink-0 ${badge.cls}`}
                    >
                      {badge.label}
                    </span>
                  </div>

                  <p className="text-xs text-slate-600 dark:text-slate-300 whitespace-pre-wrap leading-relaxed">
                    {item.message}
                  </p>

                  {isPending && (
                    <div className="flex items-center justify-end gap-2 pt-1">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => handleAck(item.id, "dismissed")}
                        className="px-2.5 py-1 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 text-[11px] font-bold flex items-center gap-1 disabled:opacity-50"
                      >
                        <X className="w-3 h-3" />
                        <span>沒做</span>
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => handleAck(item.id, "done")}
                        className="px-3 py-1 rounded-xl bg-[#4F8A6E] hover:bg-[#43785F] dark:bg-[#6EB08F] dark:hover:bg-[#5E9E7E] text-white text-[11px] font-bold flex items-center gap-1 shadow-sm disabled:opacity-50"
                      >
                        <Check className="w-3 h-3" />
                        <span>做了</span>
                      </button>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </aside>
    </div>,
    document.body
  );
};
