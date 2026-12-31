import React, { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Check, Compass, Maximize2, Minus, Sparkles, X } from "lucide-react";
import type { NavTab } from "@/components/layout/Sidebar";
import { CARD_PAD, computeCardStyle, type SpotlightBox } from "@/components/onboarding/spotlightDom";
import type { TourStep } from "@/components/onboarding/tourSteps";
import { TOUR_PAGE_LABELS } from "@/stores/useOnboardingStore";

interface Props {
  step: TourStep;
  stepIndex: number;
  totalSteps: number;
  box: SpotlightBox;
  isTall: boolean;
  sidebarRight: number;
  isStepTransition: boolean;
  nextIncompletePage: NavTab | null;
  onPrev: () => void;
  onNext: () => void;
  onCompletePage: () => void;
  onDismissAll: () => void;
  onNavigateTab: (tab: NavTab) => void;
  onStartDemo?: () => void;
}

const GLASS_CLASS =
  "bg-[#FFFDF9]/[0.72] dark:bg-[#231F1C]/[0.78] backdrop-blur-2xl backdrop-saturate-150 border border-[#D97757]/45 dark:border-[#E88D6D]/45 shadow-[inset_0_1px_0_rgba(255,255,255,0.68),0_20px_48px_-12px_rgba(21,19,17,0.34)] dark:shadow-[inset_0_1px_0_rgba(255,255,255,0.08),0_20px_48px_-12px_rgba(0,0,0,0.62)] text-[var(--wasat-text)]";

export const SpotlightCard: React.FC<Props> = ({
  step,
  stepIndex,
  totalSteps,
  box,
  isTall,
  sidebarRight,
  isStepTransition,
  nextIncompletePage,
  onPrev,
  onNext,
  onCompletePage,
  onDismissAll,
  onNavigateTab,
  onStartDemo,
}) => {
  const [minimized, setMinimized] = useState(false);

  useEffect(() => {
    setMinimized(false);
  }, [step.target]);

  const isLast = stepIndex >= totalSteps - 1;
  const pos = computeCardStyle(box, isTall, sidebarRight);
  const targetLeft = Math.round(pos.left);
  const targetTop = Math.round(pos.top);
  const minLeft = Math.max(CARD_PAD, sidebarRight + 16);
  const minTop = Math.max(CARD_PAD, window.innerHeight - 58);

  if (minimized) {
    return (
      <div
        data-spotlight-portal="true"
        data-mascot-rail="tour-card"
        data-demo-target-x={minLeft}
        data-demo-target-y={minTop}
        role="dialog"
        aria-label={`新手引導：${step.title}`}
        style={{ left: `${minLeft}px`, top: `${minTop}px` }}
        className={`fixed z-[46] max-w-[calc(100vw-28px)] rounded-full px-3.5 py-2 flex items-center gap-2.5 transition-[top,left] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${GLASS_CLASS}`}
      >
        <Compass className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
        <span className="text-[11px] font-bold truncate max-w-[200px]">
          {stepIndex + 1}/{totalSteps} · {step.title}
        </span>
        <button
          type="button"
          onClick={() => setMinimized(false)}
          title="展開引導卡"
          className="p-1 rounded-full hover:bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] transition-colors"
        >
          <Maximize2 className="w-3.5 h-3.5" />
        </button>
        <button
          type="button"
          onClick={onNext}
          className="px-2.5 py-1 rounded-full bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-[11px] font-bold inline-flex items-center gap-1"
        >
          <span>{isLast ? "完成" : "下一步"}</span>
          {isLast ? <Check className="w-3 h-3" /> : <ArrowRight className="w-3 h-3" />}
        </button>
      </div>
    );
  }

  return (
    <div
      data-spotlight-portal="true"
      data-mascot-rail="tour-card"
      data-demo-target-x={targetLeft}
      data-demo-target-y={targetTop}
      role="dialog"
      aria-label={`新手引導：${step.title}`}
      style={{ left: `${targetLeft}px`, top: `${targetTop}px` }}
      className={`fixed z-[46] w-[344px] max-w-[calc(100vw-28px)] rounded-2xl p-4 ${GLASS_CLASS} ${
        isStepTransition
          ? "transition-[top,left] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)]"
          : "transition-[top,left] duration-300 ease-out"
      }`}
    >
      <div className="flex items-center justify-between gap-2 mb-2">
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]">
          <Compass className="w-3 h-3" />
          <span>步驟 {stepIndex + 1} / {totalSteps}</span>
        </span>
        <div className="flex items-center gap-0.5">
          <button
            type="button"
            onClick={() => setMinimized(true)}
            title="收摺為單行導覽條"
            aria-label="收摺引導卡"
            className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)]/80 transition-colors"
          >
            <Minus className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={onCompletePage}
            title="關閉本頁引導（切換其他未看分頁仍會提示）"
            aria-label="關閉本頁引導"
            className="p-1 rounded-lg text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)]/80 transition-colors"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <h3 className="text-xs font-extrabold leading-snug mb-1">{step.title}</h3>
      <p className="text-[11px] leading-relaxed text-[var(--wasat-text-muted)]">{step.description}</p>

      {(step.actionButton || (step.showDemoButton && onStartDemo)) && (
        <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
          {step.actionButton && (
            <button
              type="button"
              onClick={() => {
                if (!step.actionButton?.keepPageIncomplete) onCompletePage();
                onNavigateTab(step.actionButton!.targetTab);
              }}
              className="px-3 py-1.5 rounded-xl bg-[var(--wasat-accent-soft)] hover:bg-[#D97757]/20 text-[#C46344] dark:text-[#E88D6D] text-[11px] font-bold transition-colors"
            >
              {step.actionButton.label}
            </button>
          )}
          {step.showDemoButton && onStartDemo && (
            <button
              type="button"
              onClick={onStartDemo}
              className="px-3 py-1.5 rounded-xl bg-[#4F8A6E]/[0.14] hover:bg-[#4F8A6E]/25 dark:bg-[#6EB08F]/[0.18] text-[#3B6D55] dark:text-[#8FC9AA] border border-[#4F8A6E]/25 text-[11px] font-bold inline-flex items-center gap-1 transition-colors"
            >
              <Sparkles className="w-3 h-3" />
              <span>先看 30 秒互動示範</span>
            </button>
          )}
        </div>
      )}

      <div className="mt-3.5 pt-2.5 border-t border-dashed border-[var(--wasat-border)] flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5 text-[11px] font-semibold text-[var(--wasat-text-muted)]">
          <button type="button" onClick={onCompletePage} className="hover:text-[var(--wasat-text)] transition-colors">
            略過本頁
          </button>
          <button type="button" onClick={onDismissAll} className="hover:text-[var(--wasat-text)] transition-colors">
            不再顯示
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          {stepIndex > 0 && (
            <button
              type="button"
              onClick={onPrev}
              aria-label="上一步"
              className="p-1.5 rounded-xl border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)] transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
            </button>
          )}
          {isLast && nextIncompletePage ? (
            <button
              type="button"
              onClick={() => {
                onCompletePage();
                onNavigateTab(nextIncompletePage);
              }}
              className="px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-[11px] font-bold inline-flex items-center gap-1 shadow-sm transition-colors"
            >
              <span>完成並逛{TOUR_PAGE_LABELS[nextIncompletePage]}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          ) : (
            <button
              type="button"
              onClick={onNext}
              className="px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-[11px] font-bold inline-flex items-center gap-1 shadow-sm transition-colors"
            >
              <span>{isLast ? "完成本頁" : "下一步"}</span>
              {isLast ? <Check className="w-3.5 h-3.5" /> : <ArrowRight className="w-3.5 h-3.5" />}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
