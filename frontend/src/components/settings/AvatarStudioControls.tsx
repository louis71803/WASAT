import React, { useState } from "react";
import { ChevronDown, Play, RotateCcw, Sliders } from "lucide-react";
import {
  getExpressionLabel,
  getFxLabel,
  getLoopLabel,
  getMotionLabel,
  type IkiAvatarPackSummary,
} from "@/api/avatarAssets";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface Props {
  pack: IkiAvatarPackSummary;
}

export const AvatarStudioControls: React.FC<Props> = ({ pack }) => {
  const activeExpression = useAvatarStore((s) => s.activeExpression);
  const activeLoop = useAvatarStore((s) => s.activeLoop);
  const studioOverrideActive = useAvatarStore((s) => s.studioOverrideActive);
  const fxOverrides = useAvatarStore((s) => s.fxOverrides);
  const mouthOpenOverride = useAvatarStore((s) => s.mouthOpenOverride);
  const setStudioExpression = useAvatarStore((s) => s.setStudioExpression);
  const setStudioLoop = useAvatarStore((s) => s.setStudioLoop);
  const triggerMotion = useAvatarStore((s) => s.triggerMotion);
  const setFxOverride = useAvatarStore((s) => s.setFxOverride);
  const setMouthOpenOverride = useAvatarStore((s) => s.setMouthOpenOverride);
  const resetStudioOverrides = useAvatarStore((s) => s.resetStudioOverrides);

  const [advancedOpen, setAdvancedOpen] = useState(false);

  const loops = pack.loops.some((l) => l.toLowerCase() === "idle")
    ? pack.loops
    : ["Idle", ...pack.loops];
  const disabledMotionSet = new Set(
    (pack.customSemantics?.disabledMotions ?? []).map((m) => m.trim().toLowerCase())
  );
  const visibleMotions = pack.motions.filter((m) => !disabledMotionSet.has(m.toLowerCase()));
  const defaultExpr = pack.customSemantics?.defaultExpression ?? null;
  const defaultExprLabel = defaultExpr ? getExpressionLabel(defaultExpr, pack) : null;
  const hasAnyOverride =
    studioOverrideActive ||
    mouthOpenOverride > 0 ||
    Object.values(fxOverrides).some((v) => v > 0);

  return (
    <div className="space-y-3">
      {/* Loops */}
      <div className="space-y-1.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
            待機循環（Loops · {loops.length}）
          </span>
          <button
            type="button"
            disabled={!hasAnyOverride}
            onClick={resetStudioOverrides}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-bold border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757]/55 text-[var(--wasat-text)] disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
          >
            <RotateCcw className="w-3 h-3" />
            恢復自動跟隨系統狀態
          </button>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {loops.map((loopId) => {
            const active = activeLoop.toLowerCase() === loopId.toLowerCase();
            return (
              <button
                key={loopId}
                type="button"
                title={loopId}
                onClick={() => setStudioLoop(loopId)}
                className={`px-2.5 py-1 rounded-full text-[11px] font-bold border transition-all ${
                  active
                    ? "bg-[#4F8A6E] dark:bg-[#6EB08F] text-white border-transparent shadow-sm"
                    : "bg-[var(--wasat-surface)] text-[var(--wasat-text)] border-[var(--wasat-border)] hover:border-[#4F8A6E]/55"
                }`}
              >
                {getLoopLabel(loopId, pack)}
              </button>
            );
          })}
        </div>
      </div>

      {/* Expressions */}
      {pack.expressions.length > 0 && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)]">
              表情狀態（Expressions · {pack.expressions.length}）
            </span>
            <button
              type="button"
              disabled={activeExpression === null}
              onClick={() => setStudioExpression(null)}
              className="text-[11px] font-bold text-[#D97757] dark:text-[#E88D6D] hover:underline disabled:opacity-40 disabled:no-underline"
            >
              {defaultExprLabel ? `重置預設（${defaultExprLabel}）` : "重置預設"}
            </button>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {pack.expressions.map((exprId) => {
              const effectiveExpr = activeExpression ?? defaultExpr;
              const active = effectiveExpr?.toLowerCase() === exprId.toLowerCase();
              return (
                <button
                  key={exprId}
                  type="button"
                  title={`${getExpressionLabel(exprId, pack)} (${exprId})`}
                  onClick={() => setStudioExpression(activeExpression?.toLowerCase() === exprId.toLowerCase() ? null : exprId)}
                  className={`px-2.5 py-1 rounded-full text-[11px] font-bold border transition-all ${
                    active
                      ? "bg-[#D97757] dark:bg-[#E88D6D] text-white border-transparent shadow-sm"
                      : "bg-[var(--wasat-surface)] text-[var(--wasat-text)] border-[var(--wasat-border)] hover:border-[#D97757]/55 hover:text-[#D97757] dark:hover:text-[#E88D6D]"
                  }`}
                >
                  {getExpressionLabel(exprId, pack)}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Motions */}
      {visibleMotions.length > 0 && (
        <div className="space-y-1.5">
          <span className="block text-[11px] font-semibold text-[var(--wasat-text-muted)]">
            單次動作（Motions · {visibleMotions.length}，點擊即時演出）
          </span>
          <div className="flex flex-wrap gap-1.5">
            {visibleMotions.map((motionId) => (
              <button
                key={motionId}
                type="button"
                title={`觸發 ${motionId}`}
                onClick={() => triggerMotion(motionId)}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl text-[11px] font-bold border border-[var(--wasat-border)] bg-[var(--wasat-surface)] text-[var(--wasat-text)] hover:border-[#D97757]/55 hover:bg-[var(--wasat-accent-soft)] active:scale-95 transition-all"
              >
                <Play className="w-2.5 h-2.5 text-[#D97757] dark:text-[#E88D6D]" />
                <span>{getMotionLabel(motionId, pack)}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Collapsible Advanced FX & Lip-Sync Test */}
      <div className="rounded-xl border border-dashed border-[var(--wasat-border)] bg-[var(--wasat-surface)]/70 overflow-hidden">
        <button
          type="button"
          onClick={() => setAdvancedOpen((v) => !v)}
          aria-expanded={advancedOpen}
          className="w-full px-3 py-2 flex items-center justify-between text-left text-[11px] font-bold text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)]/60 transition-colors"
        >
          <span className="inline-flex items-center gap-1.5">
            <Sliders className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            進階測試：內建漫畫特效（FX）與口型遮罩（MouthOpen）
          </span>
          <ChevronDown
            className={`w-3.5 h-3.5 text-[var(--wasat-text-muted)] transition-transform ${
              advancedOpen ? "rotate-180" : ""
            }`}
          />
        </button>

        {advancedOpen && (
          <div className="px-3 pb-3 pt-2 border-t border-dashed border-[var(--wasat-border)] space-y-2.5">
            {pack.fxParams.length > 0 && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-2">
                {pack.fxParams.map((fxId) => {
                  const val = fxOverrides[fxId] ?? 0;
                  return (
                    <label key={fxId} className="space-y-1 block">
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-semibold text-[var(--wasat-text)]">
                          {getFxLabel(fxId, pack)}
                        </span>
                        <span className="font-mono text-[10px] text-[var(--wasat-text-muted)]">
                          {val.toFixed(2)}
                        </span>
                      </div>
                      <input
                        type="range"
                        min={0}
                        max={1}
                        step={0.05}
                        value={val}
                        onChange={(e) => setFxOverride(fxId, parseFloat(e.target.value))}
                        className="w-full accent-[#D97757]"
                      />
                    </label>
                  );
                })}
              </div>
            )}

            <label className="space-y-1 block pt-1">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-semibold text-[var(--wasat-text)]">
                  口型張開測試（MouthOpen · 驗證傲嬌/貓嘴/壞笑自動遮罩淡出）
                </span>
                <span className="font-mono text-[10px] text-[var(--wasat-text-muted)]">
                  {mouthOpenOverride.toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={mouthOpenOverride}
                onChange={(e) => setMouthOpenOverride(parseFloat(e.target.value))}
                className="w-full accent-[#4F8A6E]"
              />
            </label>
          </div>
        )}
      </div>
    </div>
  );
};
