import React, { useCallback, useEffect, useState } from "react";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import {
  Activity,
  CheckCircle,
  Clock,
  Droplets,
  Eye,
  RefreshCw,
  Save,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import {
  presenceApi,
  type BreakConfig,
  type PresenceStatusResponse,
} from "@/api/presence";
import { BreakPresenceConfigFields } from "./BreakPresenceConfigFields";
import { DismissibleNoticeBanner } from "./DismissibleNoticeBanner";

function fmtDuration(sec: number | null | undefined): string {
  if (sec === null || sec === undefined) return "--";
  const s = Math.max(0, Math.floor(sec));
  const mins = Math.floor(s / 60);
  const rem = s % 60;
  return mins > 0 ? `${mins}分${String(rem).padStart(2, "0")}秒` : `${rem}秒`;
}

function presenceBadge(status: PresenceStatusResponse | null): { text: string; cls: string } {
  if (!status || status.presence_state === "away" || !status.source) {
    return {
      text: "⚪ 未連線",
      cls: "bg-slate-100 text-slate-500 border-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700",
    };
  }
  if (status.source === "host_agent") {
    const osLabel = status.os_type ? status.os_type.charAt(0).toUpperCase() + status.os_type.slice(1) : "Host";
    return {
      text: `🟢 宿主機精準在席 (${osLabel})`,
      cls: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800",
    };
  }
  return {
    text: "🟡 瀏覽器備援在席",
    cls: "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800",
  };
}

interface Props {
  embedded?: boolean;
}

export const BreakPresencePanel: React.FC<Props> = ({ embedded = false }) => {
  const [status, setStatus] = useState<PresenceStatusResponse | null>(null);
  const [draft, setDraft] = useState<BreakConfig | null>(null);
  const [tickOffsetSec, setTickOffsetSec] = useState(0);
  const [saving, setSaving] = useState(false);
  const [triggering, setTriggering] = useState<"micro" | "long" | null>(null);
  const [notice, setNotice] = useState<{ text: string; isErr: boolean } | null>(null);

  const loadStatus = useCallback(async (syncForm = false) => {
    try {
      const res = await presenceApi.getStatus();
      setStatus(res);
      setTickOffsetSec(0);
      if (syncForm) setDraft(res.config);
    } catch {
      // ignore transient error
    }
  }, []);

  useEffect(() => {
    void loadStatus(true);
    const pollTimer = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void loadStatus(false);
      }
    }, 5000);
    return () => clearInterval(pollTimer);
  }, [loadStatus]);

  const canSmoothTick = Boolean(
    status &&
      status.presence_state === "active" &&
      status.config.break_engine_enabled &&
      !status.paused_reason &&
      !status.active_break
  );

  useEffect(() => {
    if (!canSmoothTick) return;
    const secTimer = window.setInterval(() => {
      setTickOffsetSec((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(secTimer);
  }, [canSmoothTick]);

  const handleSave = async () => {
    if (!draft) return;
    setSaving(true);
    setNotice(null);
    try {
      const updated = await presenceApi.updateConfig(draft);
      setDraft(updated);
      await loadStatus(false);
      setNotice({ text: "在席與 20-20-20 微休息設定已儲存！", isErr: false });
    } catch (err: unknown) {
      setNotice({
        text: `儲存失敗: ${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleTrigger = async (breakType: "micro" | "long") => {
    setTriggering(breakType);
    setNotice(null);
    try {
      await presenceApi.triggerBreak(breakType);
      await loadStatus(false);
      setNotice({
        text: `已觸發${breakType === "long" ? "長休息" : "微休息"}！請查看 VirtualCubic / HoloCubic 陪做畫面。`,
        isErr: false,
      });
    } catch (err: unknown) {
      setNotice({
        text: `觸發失敗: ${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setTriggering(null);
    }
  };

  if (!draft) return null;

  const badge = presenceBadge(status);
  const liveOffset = canSmoothTick ? tickOffsetSec : 0;
  const liveContinuousSec = status ? status.continuous_active_sec + liveOffset : null;
  const liveNextMicroSec =
    status?.next_micro_in_sec != null ? Math.max(0, status.next_micro_in_sec - liveOffset) : null;
  const liveNextLongSec =
    status?.next_long_in_sec != null ? Math.max(0, status.next_long_in_sec - liveOffset) : null;

  const content = (
    <div className="space-y-4">
      {/* Top Status Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 flex-wrap">
          <Eye className="w-4 h-4 text-teal-500" />
          <h2 className="text-sm font-bold">在席偵測與 20-20-20 護眼休息</h2>
          <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold border ${badge.cls}`}>
            {badge.text}
          </span>
          {status?.paused_reason && (
            <span className="text-[10px] px-2 py-0.5 rounded-full font-bold bg-slate-100 dark:bg-slate-800 text-slate-500">
              暫停中：{status.paused_reason}
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={() => void loadStatus(false)}
          className="px-2 py-1 text-[11px] font-semibold rounded-lg border border-slate-200 dark:border-slate-700 text-slate-500 hover:text-indigo-500 flex items-center gap-1"
        >
          <RefreshCw className="w-3 h-3" /> 刷新狀態
        </button>
      </div>

      {/* Live Sedentary Metrics + Master Switches */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 p-3 rounded-xl bg-teal-50/60 dark:bg-teal-950/25 border border-teal-200/70 dark:border-teal-900/60">
        <div className="flex items-center gap-2 text-xs">
          <Clock className="w-4 h-4 text-teal-600 dark:text-teal-400 shrink-0" />
          <div>
            <div className="text-[10px] text-slate-500">連續久坐時間</div>
            <div className="font-mono font-bold text-slate-800 dark:text-slate-100">
              {fmtDuration(liveContinuousSec)}
            </div>
          </div>
        </div>
        <div className="text-xs">
          <div className="text-[10px] text-slate-500">距下次 20-20-20 護眼 / 長休息</div>
          <div className="font-mono font-bold text-slate-800 dark:text-slate-100">
            {fmtDuration(liveNextMicroSec)} / {fmtDuration(liveNextLongSec)}
          </div>
        </div>
        <div className="flex flex-col gap-1.5 justify-center">
          <label className="inline-flex items-center gap-2 text-xs font-bold cursor-pointer">
            <input
              type="checkbox"
              checked={draft.break_engine_enabled}
              onChange={(e) => setDraft({ ...draft, break_engine_enabled: e.target.checked })}
              className="w-3.5 h-3.5 rounded text-teal-600"
            />
            <span>啟用微休息與久坐健康引擎</span>
          </label>
          <label className="inline-flex items-center gap-2 text-xs font-bold cursor-pointer">
            <input
              type="checkbox"
              checked={draft.presence_host_enabled}
              onChange={(e) => setDraft({ ...draft, presence_host_enabled: e.target.checked })}
              className="w-3.5 h-3.5 rounded text-teal-600"
            />
            <span>啟用宿主機在席偵測</span>
          </label>
        </div>
      </div>

      {/* Dismissible Privacy & Launch Notice */}
      <DismissibleNoticeBanner
        storageKey="wasat_presence_privacy_notice"
        title="隱私保障與快速啟動方式"
        description="在席偵測僅讀取作業系統「距上次滑鼠／鍵盤輸入秒數」與「是否全螢幕」，絕不側錄按鍵文字、滑鼠座標、視窗標題或螢幕畫面，所有心跳僅送往本機 (http://127.0.0.1:3000)。Windows 使用者直接雙擊專案資料夾內的 start-wasat.bat 即可一鍵啟動系統與背景在席偵測，或雙擊 tools/setup-presence-autostart.bat 設定開機自動啟動。"
        reopenLabel="📖 隱私與啟動指引"
        dismissLabel="我已了解隱私範圍與啟動方式（隱藏提示）"
        icon={<ShieldCheck className="w-4 h-4 shrink-0 mt-0.5 text-teal-600 dark:text-teal-400" />}
        bannerClassName="p-3 rounded-xl bg-teal-50/80 dark:bg-teal-950/35 border border-teal-200 dark:border-teal-800/70 text-teal-900 dark:text-teal-100 text-xs flex flex-col sm:flex-row sm:items-start justify-between gap-3"
      >
        <div className="text-[11px] font-mono bg-slate-900 text-teal-200 px-2.5 py-1.5 rounded-lg overflow-x-auto">
          雙擊 start-wasat.bat（一鍵啟動）｜進階手動：pythonw tools/presence_agent.py
        </div>
      </DismissibleNoticeBanner>

      <BreakPresenceConfigFields
        draft={draft}
        onChange={(patch) => setDraft((prev) => (prev ? { ...prev, ...patch } : prev))}
      />

      {notice && (
        <div
          className={`p-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 ${
            notice.isErr
              ? "bg-rose-50 text-rose-600 border border-rose-200"
              : "bg-emerald-50 text-emerald-700 border border-emerald-200"
          }`}
        >
          {notice.isErr ? <XCircle className="w-4 h-4" /> : <CheckCircle className="w-4 h-4" />}
          <span>{notice.text}</span>
        </div>
      )}

      {/* Action Buttons */}
      <div className="flex flex-wrap items-center gap-2 pt-1">
        <button
          type="button"
          disabled={saving}
          onClick={() => void handleSave()}
          className="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50"
        >
          <Save className="w-3.5 h-3.5" />
          <span>{saving ? "儲存中..." : "儲存設定"}</span>
        </button>
        <button
          type="button"
          disabled={triggering !== null}
          onClick={() => void handleTrigger("micro")}
          className="px-3.5 py-2 rounded-xl border border-teal-300 dark:border-teal-700 text-teal-700 dark:text-teal-300 hover:bg-teal-50 dark:hover:bg-teal-950/50 text-xs font-bold flex items-center gap-1.5 disabled:opacity-50"
        >
          <Droplets className="w-3.5 h-3.5" />
          <span>💧 試跑微休息</span>
        </button>
        <button
          type="button"
          disabled={triggering !== null}
          onClick={() => void handleTrigger("long")}
          className="px-3.5 py-2 rounded-xl border border-amber-300 dark:border-amber-700 text-amber-700 dark:text-amber-300 hover:bg-amber-50 dark:hover:bg-amber-950/50 text-xs font-bold flex items-center gap-1.5 disabled:opacity-50"
        >
          <Activity className="w-3.5 h-3.5" />
          <span>🧘 試跑長休息</span>
        </button>
      </div>
    </div>
  );

  if (embedded) return content;

  return (
    <WarmInteractiveCard glowTone="sage" padding="md">
      {content}
    </WarmInteractiveCard>
  );
};
