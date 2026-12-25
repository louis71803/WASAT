import React, { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, FolderOpen, Sparkles } from "lucide-react";
import { getExpressionLabel } from "@/api/avatarAssets";
import { getStableIkiVersion, loadIkiRuntime, type IkiRuntimeChannel } from "@/api/ikiRuntime";
import { CompanionAvatar } from "@/components/common/CompanionAvatar";
import type { AvatarFramingMode } from "@/components/common/IkiAvatarCanvas";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { AvatarStudioControls } from "@/components/settings/AvatarStudioControls";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface Props {
  embedded?: boolean;
  assistantName?: string;
  footerRightSlot?: React.ReactNode;
}

export const AvatarPreviewPanel: React.FC<Props> = ({
  embedded = false,
  assistantName,
  footerRightSlot,
}) => {
  const storeBotName = useAppStore((s) => s.botName);
  const catalog = useAvatarStore((s) => s.catalog);
  const selectedPackId = useAvatarStore((s) => s.selectedPackId);
  const activePack = useAvatarStore((s) => s.activePack);
  const runtimeChannel = useAvatarStore((s) => s.runtimeChannel);
  const activeRuntimeChannel = useAvatarStore((s) => s.activeRuntimeChannel);
  const runtimeFallbackReason = useAvatarStore((s) => s.runtimeFallbackReason);
  const eyeTrackingEnabled = useAvatarStore((s) => s.eyeTrackingEnabled);
  const activeExpression = useAvatarStore((s) => s.activeExpression);
  const selectPack = useAvatarStore((s) => s.selectPack);
  const setRuntimeChannel = useAvatarStore((s) => s.setRuntimeChannel);
  const setRuntimeStatus = useAvatarStore((s) => s.setRuntimeStatus);
  const setEyeTrackingEnabled = useAvatarStore((s) => s.setEyeTrackingEnabled);
  const resetStudioOverrides = useAvatarStore((s) => s.resetStudioOverrides);
  const pokeAvatar = useAvatarStore((s) => s.pokeAvatar);
  const [studioFraming, setStudioFraming] = useState<AvatarFramingMode>("avatar");

  useEffect(() => () => resetStudioOverrides(), [resetStudioOverrides]);

  const stableVersion = getStableIkiVersion();
  const displayName = assistantName?.trim() || storeBotName?.trim() || "W.A.S.A.T.";

  const handleSwitchChannel = (next: IkiRuntimeChannel) => {
    if (next === runtimeChannel) return;
    setRuntimeChannel(next);
    if (!activePack) {
      void loadIkiRuntime(next).then((res) => setRuntimeStatus(res));
    }
  };

  const packOptions = useMemo<WarmSelectOption[]>(() => {
    const opts: WarmSelectOption[] = [
      {
        value: "auto",
        label: "自動選取",
        group: "預設模式",
        description: catalog[0]
          ? `目前套用：${catalog[0].name}`
          : "尚無 .iki 模型時呈現暖光徽章",
      },
      {
        value: "none",
        label: "無頭像（暖光徽章）",
        group: "預設模式",
        description: "停用 2.5D 模型，純顯示暖陶橘微光徽章",
      },
    ];
    for (const pack of catalog) {
      opts.push({
        value: pack.id,
        label: pack.name,
        group: pack.source === "official" ? "官方角色" : "自定義角色",
        description: `${pack.id} · ${pack.expressions.length} 表情 / ${pack.motions.length} 動作`,
      });
    }
    return opts;
  }, [catalog]);

  const isLatestLive =
    runtimeChannel === "latest" &&
    activeRuntimeChannel === "latest" &&
    !runtimeFallbackReason;

  const content = (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        {embedded ? (
          <p className="text-[11px] text-[var(--wasat-text-muted)]">
            2.5D 夥伴檢視工作室：即時測試表情、動作、循環、漫畫 FX 與口型遮罩
          </p>
        ) : (
          <div>
            <h2 className="text-sm font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
              <Sparkles className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
              2.5D 夥伴檢視工作室
            </h2>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              即時測試表情、動作、待機循環與視線追蹤
            </p>
          </div>
        )}

        {/* Dual-track Iki Engine Switcher */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-full p-0.5 bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] text-[11px] font-bold">
            <button
              type="button"
              onClick={() => handleSwitchChannel("stable")}
              className={`px-2.5 py-1 rounded-full transition-all ${
                runtimeChannel === "stable"
                  ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              穩定版 (v{stableVersion})
            </button>
            <button
              type="button"
              onClick={() => handleSwitchChannel("latest")}
              className={`px-2.5 py-1 rounded-full transition-all ${
                runtimeChannel === "latest"
                  ? "bg-[var(--wasat-surface)] text-[#4F8A6E] dark:text-[#6EB08F] shadow-sm"
                  : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
              }`}
            >
              最新版 (線上預覽)
            </button>
          </div>
          {isLatestLive && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800">
              <CheckCircle2 className="w-3 h-3" />
              已套用最新線上版
            </span>
          )}
        </div>
      </div>

      {runtimeFallbackReason && (
        <div className="flex items-start gap-2 px-3 py-2 rounded-xl bg-amber-50/90 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/70 text-[11px] text-amber-800 dark:text-amber-200">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
          <span>{runtimeFallbackReason}</span>
        </div>
      )}

      <div className="flex flex-col md:flex-row gap-5 items-center md:items-start">
        <div className="w-full md:w-[208px] shrink-0 flex flex-col items-center gap-2.5 p-3 rounded-2xl bg-[var(--wasat-surface)]/80 border border-dashed border-[var(--wasat-border)]">
          <button
            type="button"
            onClick={pokeAvatar}
            title="輕點測試互動彩蛋"
            className={`${
              studioFraming === "avatar" ? "rounded-full" : "rounded-2xl"
            } p-1 bg-[radial-gradient(circle_at_50%_60%,rgba(217,119,87,0.12)_0%,transparent_72%)] ring-1 ring-[#D97757]/25 hover:ring-[#D97757]/60 transition-all focus:outline-none`}
          >
            <CompanionAvatar
              size={180}
              framing={studioFraming}
              roundedClass={studioFraming === "avatar" ? "rounded-full" : "rounded-2xl"}
              alt={displayName}
            />
          </button>
          <div className="inline-flex rounded-full p-0.5 bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] text-[10px] font-bold">
            <button
              type="button"
              onClick={() => setStudioFraming("avatar")}
              className={`px-2 py-0.5 rounded-full transition-colors ${
                studioFraming === "avatar"
                  ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)]"
              }`}
            >
              頭肩頭像
            </button>
            <button
              type="button"
              onClick={() => setStudioFraming("full")}
              className={`px-2 py-0.5 rounded-full transition-colors ${
                studioFraming === "full"
                  ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)]"
              }`}
            >
              半身全覽
            </button>
          </div>
          <div className="text-center space-y-1">
            <div className="text-xs font-extrabold text-[var(--wasat-text)]">{displayName}</div>
            {activeExpression && (
              <span className="inline-block text-[10px] font-bold px-2 py-0.5 rounded-full bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]">
                {getExpressionLabel(activeExpression, activePack)}
              </span>
            )}
          </div>
        </div>

        <div className="flex-1 min-w-0 w-full space-y-3.5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-end">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
                2.5D 角色模型（.iki）
              </label>
              <WarmSelect
                size="sm"
                ariaLabel="選擇 2.5D 角色模型"
                value={selectedPackId}
                options={packOptions}
                onChange={selectPack}
              />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-xs font-semibold text-[var(--wasat-text)] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={eyeTrackingEnabled}
                  onChange={(e) => setEyeTrackingEnabled(e.target.checked)}
                />
                <span>滑鼠視線追蹤</span>
              </label>
            </div>
          </div>

          {activePack ? (
            <AvatarStudioControls pack={activePack} />
          ) : (
            <div className="p-3 rounded-xl bg-[var(--wasat-surface)]/75 border border-dashed border-[var(--wasat-border)] text-xs text-[var(--wasat-text-muted)]">
              目前尚未啟用 `.iki` 角色模型，側邊欄將優雅呈現暖陶橘微光徽章。
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <p className="text-[11px] text-[var(--wasat-text-muted)] flex items-center gap-1.5">
              <FolderOpen className="w-3.5 h-3.5 shrink-0 text-[#D97757] dark:text-[#E88D6D]" />
              <span>
                將 <code className="font-mono text-[10px]">.iki</code> 角色模型放入{" "}
                <code className="font-mono text-[10px] px-1 py-0.5 rounded bg-[var(--wasat-surface)] border border-[var(--wasat-border)]">
                  frontend/public/assets/avatar/custom/
                </code>{" "}
                即可自動偵測（不提交至 Git）
              </span>
            </p>
            {footerRightSlot}
          </div>
        </div>
      </div>
    </div>
  );

  return embedded ? (
    content
  ) : (
    <WarmInteractiveCard glowTone="terracotta" padding="md">
      {content}
    </WarmInteractiveCard>
  );
};
