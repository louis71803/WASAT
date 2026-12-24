import React from "react";
import { Link2, RefreshCw, Save, Unlink } from "lucide-react";

interface Props {
  linkedCount: number;
  lastSyncedAt: string | null;
  lastPulledAt?: string | null;
  saving: boolean;
  connecting: boolean;
  syncing: boolean;
  connected: boolean;
  enabled: boolean;
  leftSlot?: React.ReactNode;
  onConnect: () => void;
  onSyncNow: () => void;
  onDisconnect: () => void;
}

export const GoogleSyncActions: React.FC<Props> = ({
  linkedCount,
  lastSyncedAt,
  lastPulledAt,
  saving,
  connecting,
  syncing,
  connected,
  enabled,
  leftSlot,
  onConnect,
  onSyncNow,
  onDisconnect,
}) => {
  const syncLabel = lastSyncedAt
    ? lastSyncedAt.slice(0, 19).replace("T", " ")
    : "尚未同步";
  const pullLabel = lastPulledAt
    ? lastPulledAt.slice(0, 19).replace("T", " ")
    : null;

  return (
    <div className="space-y-2 pt-1">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          {leftSlot}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="submit"
            disabled={saving}
            className="px-3.5 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors"
          >
            <Save className="w-3.5 h-3.5" />
            <span>儲存設定</span>
          </button>

          <button
            type="button"
            onClick={onConnect}
            disabled={connecting || saving}
            className="px-3.5 py-2 rounded-xl border border-sky-300 dark:border-sky-800 text-sky-700 dark:text-sky-300 font-bold flex items-center gap-1.5 disabled:opacity-40"
          >
            <Link2 className="w-3.5 h-3.5" />
            <span>
              {connecting ? "導轉中..." : connected ? "重新連結 Google" : "連結 Google 帳號"}
            </span>
          </button>

          {connected && (
            <>
              <button
                type="button"
                onClick={onSyncNow}
                disabled={syncing || !enabled}
                className="px-3.5 py-2 rounded-xl border border-emerald-300 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 font-bold flex items-center gap-1.5 disabled:opacity-40"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin" : ""}`} />
                <span>{syncing ? "同步中..." : "立即雙向同步"}</span>
              </button>
              <button
                type="button"
                onClick={onDisconnect}
                disabled={saving}
                className="px-3 py-2 rounded-xl border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-400 font-bold flex items-center gap-1.5"
              >
                <Unlink className="w-3.5 h-3.5" />
                <span>中斷連結</span>
              </button>
            </>
          )}
        </div>
      </div>

      <div className="text-[11px] text-[var(--wasat-text-muted)] font-mono">
        已同步：{linkedCount} 筆 · 最後推送：{syncLabel}
        {pullLabel && ` · 最後拉取：${pullLabel}`}
      </div>
    </div>
  );
};
