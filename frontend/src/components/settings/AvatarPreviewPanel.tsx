import React, { useEffect, useMemo } from "react";
import { Eye, FolderOpen, RotateCcw, Sparkles } from "lucide-react";
import { CompanionAvatar } from "@/components/common/CompanionAvatar";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";

const MOOD_LABELS: Record<string, string> = {
  default: "待機預設",
  blink: "眨眼",
  happy: "開心",
  happy_smile: "微笑",
  thinking: "思考",
  thinking_chin: "托腮思考",
  focused: "專注",
  caring: "關懷",
  playful: "調皮",
  shy: "害羞",
  surprised: "驚訝",
  disgusted: "嫌棄",
  sleepy: "犯睏",
  sleepy_yawn: "打哈欠",
  sleepy_doze: "打瞌睡",
  break_water: "喝水休息",
  break_look_far: "望遠護眼",
  break_stretch: "伸展放鬆",
  break_breathe: "深呼吸",
};

const labelForMood = (id: string): string => MOOD_LABELS[id] ?? id;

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
  const activeManifest = useAvatarStore((s) => s.activeManifest);
  const eyeTrackingEnabled = useAvatarStore((s) => s.eyeTrackingEnabled);
  const blinkEnabled = useAvatarStore((s) => s.blinkEnabled);
  const manualPreviewMood = useAvatarStore((s) => s.manualPreviewMood);
  const selectPack = useAvatarStore((s) => s.selectPack);
  const setEyeTrackingEnabled = useAvatarStore((s) => s.setEyeTrackingEnabled);
  const setBlinkEnabled = useAvatarStore((s) => s.setBlinkEnabled);
  const setManualPreviewMood = useAvatarStore((s) => s.setManualPreviewMood);
  const recordPoke = useAvatarStore((s) => s.recordPoke);

  useEffect(() => () => setManualPreviewMood(null), [setManualPreviewMood]);

  const displayName =
    assistantName?.trim() || storeBotName?.trim() || "W.A.S.A.T.";

  const packOptions = useMemo<WarmSelectOption[]>(() => {
    const opts: WarmSelectOption[] = [
      {
        value: "auto",
        label: "自動選取",
        group: "預設模式",
        description: catalog[0]
          ? `目前套用：${catalog[0].name}`
          : "尚無角色包時呈現暖光徽章",
      },
      {
        value: "none",
        label: "無頭像（暖光徽章）",
        group: "預設模式",
        description: "停用角色圖片，純顯示暖陶橘微光徽章",
      },
    ];
    for (const pack of catalog) {
      opts.push({
        value: pack.id,
        label: pack.name,
        group: pack.source === "official" ? "官方角色" : "自定義角色",
        description: `${pack.id} · ${pack.moodCount} 組表情`,
      });
    }
    return opts;
  }, [catalog]);

  const moodEntries = useMemo(
    () =>
      activeManifest
        ? Object.entries(activeManifest.moods).map(([id, entry]) => ({
            id,
            label: labelForMood(id),
            isLayered: entry.mode === "layered",
          }))
        : [],
    [activeManifest]
  );

  const content = (
    <div className="space-y-3.5">
      {embedded ? (
        <p className="text-[11px] text-[var(--wasat-text-muted)]">
          同步預覽全部表情狀態，眼睛跟隨滑鼠移動
        </p>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
              <Sparkles className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
              夥伴頭像與表情
            </h2>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              同步預覽全部表情狀態，眼睛跟隨滑鼠移動
            </p>
          </div>
          <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] text-[var(--wasat-text-muted)]">
            {activePack
              ? `${activePack.source === "official" ? "官方" : "自定義"} · ${activePack.name} (${moodEntries.length})`
              : "暖光徽章模式"}
          </span>
        </div>
      )}

      <div className="flex flex-col md:flex-row gap-5 items-center md:items-start">
        <div className="w-full md:w-44 shrink-0 flex flex-col items-center gap-2.5 p-3.5 rounded-2xl bg-[var(--wasat-surface)]/80 border border-dashed border-[var(--wasat-border)]">
          <button
            type="button"
            onClick={() => {
              if (manualPreviewMood) setManualPreviewMood(null);
              recordPoke();
            }}
            title="輕點測試互動反應"
            className="rounded-full p-1 ring-2 ring-[#D97757]/35 dark:ring-[#E88D6D]/35 hover:ring-[#D97757]/70 transition-all shadow-sm focus:outline-none"
          >
            <CompanionAvatar size={112} alt={displayName} />
          </button>
          <div className="text-center space-y-1">
            <div className="text-xs font-extrabold text-[var(--wasat-text)]">
              {displayName}
            </div>
            {manualPreviewMood && (
              <span className="inline-block text-[10px] font-bold px-2 py-0.5 rounded-full bg-[var(--wasat-accent-soft)] text-[#C46344] dark:text-[#E88D6D]">
                {labelForMood(manualPreviewMood)}
              </span>
            )}
          </div>
        </div>

        <div className="flex-1 min-w-0 w-full space-y-3.5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-end">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">
                角色頭像包
              </label>
              <WarmSelect
                size="sm"
                ariaLabel="選擇角色頭像包"
                value={selectedPackId}
                options={packOptions}
                onChange={(val) => void selectPack(val)}
              />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-xs font-semibold text-[var(--wasat-text)] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={eyeTrackingEnabled}
                  onChange={(e) => setEyeTrackingEnabled(e.target.checked)}
                />
                <span>滑鼠眼動追蹤</span>
              </label>
              <label className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-xs font-semibold text-[var(--wasat-text)] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={blinkEnabled}
                  onChange={(e) => setBlinkEnabled(e.target.checked)}
                />
                <span>待機自然眨眼</span>
              </label>
            </div>
          </div>

          {moodEntries.length > 0 ? (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] font-semibold text-[var(--wasat-text-muted)] flex items-center gap-1">
                  <span>表情即時預覽（共 {moodEntries.length} 組，</span>
                  <Eye className="w-3 h-3 inline text-[#4F8A6E] dark:text-[#6EB08F]" />
                  <span>跟隨滑鼠）</span>
                </span>
                <button
                  type="button"
                  disabled={manualPreviewMood === null}
                  onClick={() => setManualPreviewMood(null)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-bold border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757]/55 text-[var(--wasat-text)] disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
                >
                  <RotateCcw className="w-3 h-3" />
                  恢復自動跟隨系統狀態
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {moodEntries.map((mood) => {
                  const active = manualPreviewMood === mood.id;
                  return (
                    <button
                      key={mood.id}
                      type="button"
                      title={`${mood.label} (${mood.id})${mood.isLayered ? " · 跟隨滑鼠" : ""}`}
                      onClick={() => setManualPreviewMood(active ? null : mood.id)}
                      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold border transition-all ${
                        active
                          ? "bg-[#D97757] dark:bg-[#E88D6D] text-white border-transparent shadow-sm"
                          : "bg-[var(--wasat-surface)] text-[var(--wasat-text)] border-[var(--wasat-border)] hover:border-[#D97757]/55 hover:text-[#D97757] dark:hover:text-[#E88D6D]"
                      }`}
                    >
                      {mood.isLayered && (
                        <Eye
                          className={`w-3 h-3 shrink-0 ${
                            active ? "text-white/90" : "text-[#4F8A6E] dark:text-[#6EB08F]"
                          }`}
                        />
                      )}
                      <span>{mood.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ) : (
            <div className="p-3 rounded-xl bg-[var(--wasat-surface)]/75 border border-dashed border-[var(--wasat-border)] text-xs text-[var(--wasat-text-muted)]">
              目前未啟用角色圖片，側邊欄與對話頁將優雅呈現暖陶橘微光徽章。
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <p className="text-[11px] text-[var(--wasat-text-muted)] flex items-center gap-1.5">
              <FolderOpen className="w-3.5 h-3.5 shrink-0 text-[#D97757] dark:text-[#E88D6D]" />
              <span>
                將自定義角色包放入{" "}
                <code className="font-mono text-[10px] px-1 py-0.5 rounded bg-[var(--wasat-surface)] border border-[var(--wasat-border)]">
                  frontend/public/assets/avatar/custom/&lt;名稱&gt;/
                </code>{" "}
                即可自動偵測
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
