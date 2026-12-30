import React from "react";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

interface Props {
  debounceMs: number;
  reactOnlyEnabled: boolean;
  disabled?: boolean;
  onChangeDebounceMs: (ms: number) => void;
  onChangeReactOnlyEnabled: (enabled: boolean) => void;
}

const DEBOUNCE_OPTIONS: WarmSelectOption[] = [
  { value: "0", label: "關閉 (0s)" },
  { value: "2000", label: "2 秒" },
  { value: "2500", label: "2.5 秒 (預設)" },
  { value: "3500", label: "3.5 秒" },
  { value: "5000", label: "5 秒" },
];

export const DiscordRhythmControls: React.FC<Props> = ({
  debounceMs,
  reactOnlyEnabled,
  disabled = false,
  onChangeDebounceMs,
  onChangeReactOnlyEnabled,
}) => {
  const selectValue = DEBOUNCE_OPTIONS.some((o) => Number(o.value) === debounceMs)
    ? String(debounceMs)
    : "2500";

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1 border-t border-[var(--wasat-border)]">
      <div>
        <label className="block text-[11px] font-semibold text-slate-500 mb-1">
          連發訊息合併等待（秒）
        </label>
        <WarmSelect
          value={selectValue}
          options={DEBOUNCE_OPTIONS}
          disabled={disabled}
          ariaLabel="連發訊息合併等待"
          onChange={(val) => onChangeDebounceMs(Number(val))}
        />
      </div>
      <div className="flex items-end pb-1">
        <label className="flex items-center gap-2 text-xs font-medium text-[var(--wasat-text)] cursor-pointer select-none">
          <input
            type="checkbox"
            checked={reactOnlyEnabled}
            disabled={disabled}
            onChange={(e) => onChangeReactOnlyEnabled(e.target.checked)}
            className="w-4 h-4 rounded accent-[#D97757] cursor-pointer"
          />
          <span>短句道別／附和僅回 Emoji 反應（不硬聊）</span>
        </label>
      </div>
    </div>
  );
};
