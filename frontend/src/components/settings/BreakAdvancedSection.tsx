import React, { useState } from "react";
import { Activity, ChevronDown, Droplets, SlidersHorizontal } from "lucide-react";
import type { BreakConfig, BreakType } from "@/api/presence";

interface Props {
  draft: BreakConfig;
  deskKeywords: string;
  triggeringBreak: BreakType | null;
  onBreakChange: (patch: Partial<BreakConfig>) => void;
  onDeskKeywordsChange: (value: string) => void;
  onTriggerBreak: (breakType: BreakType) => Promise<void>;
}

const SILENCE_TOGGLES: ReadonlyArray<{ key: keyof BreakConfig; label: string }> = [
  { key: "break_pause_during_away_schedule", label: "Google 日曆外出行程自動靜默" },
  { key: "break_pause_during_fullscreen", label: "全螢幕遊戲／影片暫停" },
  { key: "break_pause_during_pomodoro", label: "番茄鐘進行中暫停" },
  { key: "break_notify_discord", label: "護眼提醒同步推至 Discord #notify" },
];

export const BreakAdvancedSection: React.FC<Props> = ({
  draft,
  deskKeywords,
  triggeringBreak,
  onBreakChange,
  onDeskKeywordsChange,
  onTriggerBreak,
}) => {
  const [expanded, setExpanded] = useState(false);

  const numChange = (key: keyof BreakConfig, fallback: number) => (e: React.ChangeEvent<HTMLInputElement>) => {
    const parsed = Number.parseInt(e.target.value, 10);
    onBreakChange({ [key]: Number.isNaN(parsed) ? fallback : parsed });
  };

  const numCls =
    "w-full px-2.5 py-1.5 text-xs font-mono rounded-lg border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#191614] text-[var(--wasat-text)] focus:outline-none focus:border-[#D97757] dark:focus:border-[#E88D6D]";
  const codeCls =
    "px-1.5 py-0.5 rounded bg-[#EFEAE0] dark:bg-[#2E2925] text-[#B85A3A] dark:text-[#E88D6D] font-mono text-[10px]";

  return (
    <div className="rounded-xl border border-[#E6DCCE] dark:border-[#3A342E] bg-[#FAF6F0]/65 dark:bg-[#221F1C] overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
        className="w-full px-3.5 py-2.5 flex items-center justify-between gap-2 text-xs font-bold text-[var(--wasat-text)] hover:bg-[#F3EDE2]/70 dark:hover:bg-[#2A2622]/70 transition-colors"
      >
        <span className="inline-flex items-center gap-2">
          <SlidersHorizontal className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
          <span>進階節奏、日曆靜默與試跑設定</span>
        </span>
        <ChevronDown className={`w-4 h-4 text-[var(--wasat-text-muted)] transition-transform duration-150 ${expanded ? "rotate-180" : ""}`} />
      </button>

      {expanded && (
        <div className="px-3.5 pb-3.5 pt-2.5 border-t border-dashed border-[#E6DCCE] dark:border-[#3A342E] space-y-3.5 text-xs">
          <div className="space-y-2">
            <div className="text-[11px] font-bold text-[var(--wasat-text)]">休息節奏與閒置門檻</div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              <label className="space-y-1 text-[11px] text-[var(--wasat-text-muted)]">
                <span>微休息間隔 (分)</span>
                <input type="number" min={5} max={120} value={draft.break_micro_interval_min} onChange={numChange("break_micro_interval_min", 20)} className={numCls} />
              </label>
              <label className="space-y-1 text-[11px] text-[var(--wasat-text-muted)]">
                <span>微休息持續 (秒)</span>
                <input type="number" min={10} max={120} value={draft.break_micro_duration_sec} onChange={numChange("break_micro_duration_sec", 20)} className={numCls} />
              </label>
              <label className="space-y-1 text-[11px] text-[var(--wasat-text-muted)]">
                <span>長休息間隔 (分)</span>
                <input type="number" min={20} max={240} value={draft.break_long_interval_min} onChange={numChange("break_long_interval_min", 60)} className={numCls} />
              </label>
              <label className="space-y-1 text-[11px] text-[var(--wasat-text-muted)]">
                <span>長休息持續 (分)</span>
                <input
                  type="number"
                  min={1}
                  max={15}
                  value={Math.max(1, Math.round(draft.break_long_duration_sec / 60))}
                  onChange={(e) => {
                    const m = Number.parseInt(e.target.value, 10);
                    onBreakChange({ break_long_duration_sec: Math.min(900, Math.max(60, (Number.isNaN(m) ? 5 : m) * 60)) });
                  }}
                  className={numCls}
                />
              </label>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <label className="space-y-1 text-[11px] text-[var(--wasat-text-muted)]">
                <span>延後冷卻 (分)</span>
                <input type="number" min={1} max={30} value={draft.break_snooze_min} onChange={numChange("break_snooze_min", 5)} className={numCls} />
              </label>
              <label className="space-y-1 text-[11px] text-[var(--wasat-text-muted)]">
                <span>閒置暫停 (秒)</span>
                <input type="number" min={30} max={600} value={draft.break_idle_pause_sec} onChange={numChange("break_idle_pause_sec", 120)} className={numCls} />
              </label>
              <label className="space-y-1 text-[11px] text-[var(--wasat-text-muted)]">
                <span>離席歸零 (秒)</span>
                <input type="number" min={60} max={3600} value={draft.break_idle_reset_sec} onChange={numChange("break_idle_reset_sec", 300)} className={numCls} />
              </label>
            </div>
          </div>

          <div className="space-y-2 pt-2.5 border-t border-dashed border-[#E6DCCE] dark:border-[#3A342E]">
            <div className="text-[11px] font-bold text-[var(--wasat-text)]">靜默條件與推播整合</div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {SILENCE_TOGGLES.map(({ key, label }) => (
                <label key={key} className="inline-flex items-center gap-2 text-xs text-[var(--wasat-text)] cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={Boolean(draft[key])}
                    onChange={(e) => onBreakChange({ [key]: e.target.checked })}
                    className="w-3.5 h-3.5 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer"
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>
            <div className="flex flex-col sm:flex-row sm:items-center gap-1.5 pt-1">
              <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)] shrink-0">桌前行程白名單關鍵字</span>
              <input
                type="text"
                value={deskKeywords}
                onChange={(e) => onDeskKeywordsChange(e.target.value)}
                placeholder="寫程式,讀書,辦公,自習,coding,study,work,focus"
                className="flex-1 px-2.5 py-1.5 rounded-lg border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#191614] text-xs text-[var(--wasat-text)] focus:outline-none focus:border-[#D97757] dark:focus:border-[#E88D6D]"
              />
            </div>
          </div>

          <div className="pt-2.5 border-t border-dashed border-[#E6DCCE] dark:border-[#3A342E] flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
            <div className="text-[11px] text-[var(--wasat-text-muted)] leading-relaxed space-y-0.5">
              <p>僅讀取系統閒置秒數與是否全螢幕，絕不側錄按鍵文字或螢幕畫面，心跳僅送往本機。</p>
              <p>
                雙擊 <code className={codeCls}>start-wasat.bat</code> 或{" "}
                <code className={codeCls}>tools/setup-presence-autostart.bat</code> 即可啟用在席偵測。
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                disabled={triggeringBreak !== null}
                onClick={() => void onTriggerBreak("micro")}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[#4F8A6E]/40 text-[#4F8A6E] dark:text-[#6EB08F] hover:bg-[#4F8A6E]/10 text-xs font-bold transition-colors disabled:opacity-50"
              >
                <Droplets className="w-3.5 h-3.5" />
                <span>{triggeringBreak === "micro" ? "試跑中..." : "試跑微休息"}</span>
              </button>
              <button
                type="button"
                disabled={triggeringBreak !== null}
                onClick={() => void onTriggerBreak("long")}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-[#D97757]/40 text-[#D97757] dark:text-[#E88D6D] hover:bg-[#D97757]/10 text-xs font-bold transition-colors disabled:opacity-50"
              >
                <Activity className="w-3.5 h-3.5" />
                <span>{triggeringBreak === "long" ? "試跑中..." : "試跑長休息"}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
