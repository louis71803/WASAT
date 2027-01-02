import React from "react";

const PRESET_ICONS = ["💪", "📚", "💧", "🧘", "🏃", "🍎", "💤", "🎸", "✍️", "✨"];
const PRESET_COLORS = [
  "#4F8A6E", "#D97757", "#D4954A", "#6D9B83",
  "#C86D51", "#8B7D6B", "#3B82F6", "#A855F7",
];

interface Props {
  icon: string;
  color: string;
  onChangeIcon: (val: string) => void;
  onChangeColor: (hex: string) => void;
}

export const HabitAppearanceFields: React.FC<Props> = ({
  icon,
  color,
  onChangeIcon,
  onChangeColor,
}) => (
  <>
    <div className="space-y-1.5">
      <label className="font-bold text-[var(--wasat-text)]">
        代表圖示 (Emoji)
      </label>
      <div className="flex items-center gap-1.5 flex-wrap">
        {PRESET_ICONS.map((em) => (
          <button
            key={em}
            type="button"
            onClick={() => onChangeIcon(em)}
            className={`w-8 h-8 rounded-xl text-base flex items-center justify-center border transition-all ${
              icon === em
                ? "border-[#D97757] bg-[var(--wasat-accent-soft)] scale-105"
                : "border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/40 hover:bg-[var(--wasat-surface-muted)]"
            }`}
          >
            {em}
          </button>
        ))}
        <input
          type="text"
          value={icon}
          onChange={(e) => onChangeIcon(e.target.value)}
          maxLength={4}
          className="w-12 px-2 py-1.5 text-center rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/40 text-[var(--wasat-text)] outline-none focus:border-[#D97757]"
        />
      </div>
    </div>

    <div className="space-y-1.5">
      <label className="font-bold text-[var(--wasat-text)]">
        熱力圖主題色系
      </label>
      <div className="flex items-center gap-2 flex-wrap">
        {PRESET_COLORS.map((hex) => (
          <button
            key={hex}
            type="button"
            onClick={() => onChangeColor(hex)}
            className={`w-7 h-7 rounded-full border-2 transition-transform ${
              color.toUpperCase() === hex
                ? "border-[var(--wasat-text)] scale-110"
                : "border-transparent"
            }`}
            style={{ backgroundColor: hex }}
          />
        ))}
      </div>
    </div>
  </>
);
