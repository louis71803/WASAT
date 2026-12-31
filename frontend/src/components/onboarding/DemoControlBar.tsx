import React from "react";
import { Pause, Play, SkipForward, Sparkles, X } from "lucide-react";
import { computeDemoCardStyle, type SpotlightBox } from "@/components/onboarding/spotlightDom";
import { useOnboardingDemoStore } from "@/stores/useOnboardingDemoStore";

interface Props {
  box: SpotlightBox | null;
  isTall: boolean;
  sidebarRight: number;
  isStepTransition: boolean;
  onNextAct: () => void;
  onStopDemo: (handoffToSettings: boolean) => void;
}

export const DemoControlBar: React.FC<Props> = ({
  box,
  isTall,
  sidebarRight,
  isStepTransition,
  onNextAct,
  onStopDemo,
}) => {
  const active = useOnboardingDemoStore((s) => s.active);
  const paused = useOnboardingDemoStore((s) => s.paused);
  const act = useOnboardingDemoStore((s) => s.act);
  const caption = useOnboardingDemoStore((s) => s.caption);
  const togglePause = useOnboardingDemoStore((s) => s.togglePause);

  if (!active) return null;

  const pos = computeDemoCardStyle(box, isTall, sidebarRight);
  const targetLeft = Math.round(pos.left);
  const targetTop = Math.round(pos.top);
  const posStyle: React.CSSProperties = {
    left: `${targetLeft}px`,
    top: `${targetTop}px`,
  };

  return (
    <div
      data-spotlight-portal="true"
      data-mascot-rail="demo-card"
      data-demo-target-x={targetLeft}
      data-demo-target-y={targetTop}
      role="status"
      aria-live="polite"
      style={posStyle}
      className={`fixed z-[47] w-[352px] max-w-[calc(100vw-28px)] rounded-2xl p-3.5 bg-[#FFFDF9]/[0.78] dark:bg-[#231F1C]/[0.84] backdrop-blur-2xl backdrop-saturate-150 border border-[#D97757]/50 dark:border-[#E88D6D]/50 shadow-[inset_0_1px_0_rgba(255,255,255,0.72),0_20px_48px_-12px_rgba(21,19,17,0.34)] dark:shadow-[inset_0_1px_0_rgba(255,255,255,0.08),0_20px_48px_-12px_rgba(0,0,0,0.62)] text-[var(--wasat-text)] transition-[top,left] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${
        isStepTransition ? "wasat-spotlight-card-in" : ""
      }`}
    >
      <div className="flex items-center justify-between gap-2 mb-1.5">
        <div className="flex items-center gap-1.5 min-w-0">
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] shrink-0">
            <Sparkles className="w-3 h-3" />
            <span>互動示範</span>
          </span>
          <span className="text-[11px] font-extrabold text-[var(--wasat-text-muted)] shrink-0">
            第 {act} / 4 幕
          </span>
        </div>

        <button
          type="button"
          onClick={() => onStopDemo(false)}
          title="退出互動示範"
          aria-label="退出互動示範"
          className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)]/80 transition-colors shrink-0"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      <p className="text-xs font-bold leading-relaxed text-[var(--wasat-text)]">{caption}</p>

      <div className="mt-3 pt-2.5 border-t border-dashed border-[var(--wasat-border)] flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={togglePause}
            className="px-2.5 py-1 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 hover:bg-[var(--wasat-surface-muted)] text-[11px] font-bold inline-flex items-center gap-1 transition-colors"
          >
            {paused ? <Play className="w-3 h-3" /> : <Pause className="w-3 h-3" />}
            <span>{paused ? "繼續" : "暫停"}</span>
          </button>

          <button
            type="button"
            onClick={onNextAct}
            className="px-2.5 py-1 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 hover:bg-[var(--wasat-surface-muted)] text-[11px] font-bold inline-flex items-center gap-1 transition-colors"
          >
            <SkipForward className="w-3 h-3" />
            <span>{act >= 4 ? "去設定" : "下一幕"}</span>
          </button>
        </div>

        <button
          type="button"
          onClick={() => onStopDemo(true)}
          title="無痕結束示範並前往設定 AI 供應商"
          className="px-3 py-1 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-[11px] font-bold shadow-sm transition-colors shrink-0"
        >
          結束並設定
        </button>
      </div>
    </div>
  );
};
