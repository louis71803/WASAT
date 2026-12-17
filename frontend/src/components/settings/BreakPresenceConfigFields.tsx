import React from "react";
import type { BreakConfig } from "@/api/presence";

interface Props {
  draft: BreakConfig;
  onChange: (patch: Partial<BreakConfig>) => void;
}

export const BreakPresenceConfigFields: React.FC<Props> = ({ draft, onChange }) => {
  const numChange = (key: keyof BreakConfig, fallback: number) => (
    e: React.ChangeEvent<HTMLInputElement>
  ) => {
    const parsed = parseInt(e.target.value, 10);
    onChange({ [key]: Number.isNaN(parsed) ? fallback : parsed });
  };

  return (
    <div className="space-y-4">
      {/* Evidence-based Rhythm Inputs */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/70 space-y-2">
          <div className="text-xs font-bold text-slate-700 dark:text-slate-200">
            👁️ 微休息節奏（護眼喝水）
          </div>
          <p className="text-[10px] text-slate-500">
            預設 20 分鐘 / 20 秒 — 美國眼科醫學會 20-20-20 護眼法則
          </p>
          <div className="grid grid-cols-2 gap-2">
            <label className="text-[11px] font-semibold text-slate-500 space-y-1">
              <span>間隔 (分鐘, 5–120)</span>
              <input
                type="number"
                min={5}
                max={120}
                value={draft.break_micro_interval_min}
                onChange={numChange("break_micro_interval_min", 20)}
                className="w-full px-2.5 py-1.5 text-xs font-mono rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
              />
            </label>
            <label className="text-[11px] font-semibold text-slate-500 space-y-1">
              <span>持續 (秒, 10–120)</span>
              <input
                type="number"
                min={10}
                max={120}
                value={draft.break_micro_duration_sec}
                onChange={numChange("break_micro_duration_sec", 20)}
                className="w-full px-2.5 py-1.5 text-xs font-mono rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
              />
            </label>
          </div>
        </div>

        <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/70 space-y-2">
          <div className="text-xs font-bold text-slate-700 dark:text-slate-200">
            🧘 長休息節奏（久坐伸展）
          </div>
          <p className="text-[10px] text-slate-500">
            預設 60 分鐘 / 5 分鐘 — 久坐起身伸展建議
          </p>
          <div className="grid grid-cols-2 gap-2">
            <label className="text-[11px] font-semibold text-slate-500 space-y-1">
              <span>間隔 (分鐘, 20–240)</span>
              <input
                type="number"
                min={20}
                max={240}
                value={draft.break_long_interval_min}
                onChange={numChange("break_long_interval_min", 60)}
                className="w-full px-2.5 py-1.5 text-xs font-mono rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
              />
            </label>
            <label className="text-[11px] font-semibold text-slate-500 space-y-1">
              <span>持續 (分鐘, 1–15)</span>
              <input
                type="number"
                min={1}
                max={15}
                value={Math.max(1, Math.round(draft.break_long_duration_sec / 60))}
                onChange={(e) => {
                  const mins = parseInt(e.target.value, 10);
                  onChange({
                    break_long_duration_sec: Math.min(900, Math.max(60, (Number.isNaN(mins) ? 5 : mins) * 60)),
                  });
                }}
                className="w-full px-2.5 py-1.5 text-xs font-mono rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900"
              />
            </label>
          </div>
        </div>
      </div>

      {/* Snooze & Idle Reset */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <label className="text-[11px] font-semibold text-slate-500 space-y-1">
          <span>延後冷卻 (分鐘, 1–30)</span>
          <input
            type="number"
            min={1}
            max={30}
            value={draft.break_snooze_min}
            onChange={numChange("break_snooze_min", 5)}
            className="w-full px-2.5 py-1.5 text-xs font-mono rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </label>
        <label className="text-[11px] font-semibold text-slate-500 space-y-1">
          <span>閒置暫停門檻 (秒)</span>
          <input
            type="number"
            min={30}
            max={600}
            value={draft.break_idle_pause_sec}
            onChange={numChange("break_idle_pause_sec", 120)}
            className="w-full px-2.5 py-1.5 text-xs font-mono rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </label>
        <label className="text-[11px] font-semibold text-slate-500 space-y-1">
          <span>離席歸零門檻 (秒, 預設 300)</span>
          <input
            type="number"
            min={60}
            max={3600}
            value={draft.break_idle_reset_sec}
            onChange={numChange("break_idle_reset_sec", 300)}
            className="w-full px-2.5 py-1.5 text-xs font-mono rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
          />
        </label>
      </div>

      {/* Four Health-First Optional Toggles */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
        <label className="flex items-start gap-2.5 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 cursor-pointer">
          <input
            type="checkbox"
            checked={draft.break_pause_during_fullscreen}
            onChange={(e) => onChange({ break_pause_during_fullscreen: e.target.checked })}
            className="mt-0.5 w-3.5 h-3.5 rounded text-indigo-600"
          />
          <span className="text-[11px] leading-snug">
            <strong className="text-slate-700 dark:text-slate-200">
              全螢幕遊戲／影片／簡報時暫停提醒
            </strong>
            <span className="block text-[10px] text-slate-400">預設關閉 — 健康優先</span>
          </span>
        </label>

        <label className="flex items-start gap-2.5 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 cursor-pointer">
          <input
            type="checkbox"
            checked={draft.break_pause_during_pomodoro}
            onChange={(e) => onChange({ break_pause_during_pomodoro: e.target.checked })}
            className="mt-0.5 w-3.5 h-3.5 rounded text-indigo-600"
          />
          <span className="text-[11px] leading-snug">
            <strong className="text-slate-700 dark:text-slate-200">
              番茄鐘專注進行中暫停提醒
            </strong>
            <span className="block text-[10px] text-slate-400">預設關閉 — 健康優先</span>
          </span>
        </label>

        <label className="flex items-start gap-2.5 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 cursor-pointer">
          <input
            type="checkbox"
            checked={draft.break_pause_during_away_schedule}
            onChange={(e) => onChange({ break_pause_during_away_schedule: e.target.checked })}
            className="mt-0.5 w-3.5 h-3.5 rounded text-indigo-600"
          />
          <span className="text-[11px] leading-snug">
            <strong className="text-slate-700 dark:text-slate-200">
              Google 日曆外出行程時自動靜默
            </strong>
            <span className="block text-[10px] text-slate-400">預設開啟（打球／爬山／聚餐不打擾）</span>
          </span>
        </label>

        <label className="flex items-start gap-2.5 p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 cursor-pointer">
          <input
            type="checkbox"
            checked={draft.break_notify_discord}
            onChange={(e) => onChange({ break_notify_discord: e.target.checked })}
            className="mt-0.5 w-3.5 h-3.5 rounded text-indigo-600"
          />
          <span className="text-[11px] leading-snug">
            <strong className="text-slate-700 dark:text-slate-200">
              同時推送休息提醒至 Discord #notify
            </strong>
            <span className="block text-[10px] text-slate-400">預設關閉（僅推 Web 與 HoloCubic）</span>
          </span>
        </label>
      </div>
    </div>
  );
};
