import React from "react";
import { createPortal } from "react-dom";
import { Pause, Play, SkipForward, Sparkles, X } from "lucide-react";
import { useOnboardingDemoStore } from "@/stores/useOnboardingDemoStore";

interface Props {
  onNextAct: () => void;
  onStopDemo: (handoffToSettings: boolean) => void;
}

export const DemoControlBar: React.FC<Props> = ({ onNextAct, onStopDemo }) => {
  const active = useOnboardingDemoStore((s) => s.active);
  const paused = useOnboardingDemoStore((s) => s.paused);
  const act = useOnboardingDemoStore((s) => s.act);
  const caption = useOnboardingDemoStore((s) => s.caption);
  const togglePause = useOnboardingDemoStore((s) => s.togglePause);

  if (!active || typeof document === "undefined") return null;

  return createPortal(
    <div
      data-spotlight-portal="true"
      role="status"
      aria-live="polite"
      className="fixed top-3 left-1/2 -translate-x-1/2 z-[47] max-w-[calc(100vw-24px)] rounded-full px-3.5 py-2 bg-[#FFFDF9]/[0.82] dark:bg-[#231F1C]/[0.86] backdrop-blur-2xl backdrop-saturate-150 border border-[#D97757]/50 dark:border-[#E88D6D]/50 shadow-[inset_0_1px_0_rgba(255,255,255,0.7),0_16px_38px_-10px_rgba(21,19,17,0.34)] text-[var(--wasat-text)] flex flex-wrap items-center justify-center gap-2.5 text-xs"
    >
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-extrabold bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D] shrink-0">
        <Sparkles className="w-3 h-3" />
        <span>互動示範 · 零寫入</span>
      </span>

      <span className="font-bold text-[11px] text-[var(--wasat-text)] truncate max-w-[340px]">
        第 {act}/4 幕 · {caption}
      </span>

      <div className="flex items-center gap-1 shrink-0">
        <button
          type="button"
          onClick={togglePause}
          className="px-2.5 py-1 rounded-full border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 hover:bg-[var(--wasat-surface-muted)] text-[11px] font-bold inline-flex items-center gap-1 transition-colors"
        >
          {paused ? <Play className="w-3 h-3" /> : <Pause className="w-3 h-3" />}
          <span>{paused ? "繼續" : "暫停"}</span>
        </button>

        <button
          type="button"
          onClick={onNextAct}
          className="px-2.5 py-1 rounded-full border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 hover:bg-[var(--wasat-surface-muted)] text-[11px] font-bold inline-flex items-center gap-1 transition-colors"
        >
          <SkipForward className="w-3 h-3" />
          <span>{act >= 4 ? "去設定" : "下一幕"}</span>
        </button>

        <button
          type="button"
          onClick={() => onStopDemo(true)}
          title="無痕結束示範並前往設定 AI 供應商"
          className="px-2.5 py-1 rounded-full bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-[11px] font-bold inline-flex items-center gap-1 shadow-sm transition-colors"
        >
          <X className="w-3 h-3" />
          <span>結束並設定</span>
        </button>
      </div>
    </div>,
    document.body
  );
};
