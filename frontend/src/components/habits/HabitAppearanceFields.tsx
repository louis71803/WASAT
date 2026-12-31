import React from "react";

const PRESET_ICONS = ["💪", "📚", "💧", "🧘", "🏃", "🍎", "💤", "🎸", "✍️", "✨"];
const PRESET_COLORS = [
  "#22C55E", "#10B981", "#3B82F6", "#6366F1",
  "#A855F7", "#EC4899", "#F97316", "#EAB308",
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
      <label className="font-bold text-slate-700 dark:text-slate-300">
        代表圖示 (Emoji)
      </label>
      <div className="flex items-center gap-2 flex-wrap">
        {PRESET_ICONS.map((em) => (
          <button
            key={em}
            type="button"
            onClick={() => onChangeIcon(em)}
            className={`w-8 h-8 rounded-xl text-base flex items-center justify-center border transition-all ${
              icon === em
                ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950/80 scale-105"
                : "border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-800"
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
          className="w-14 px-2 py-1.5 text-center rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
        />
      </div>
    </div>

    <div className="space-y-1.5">
      <label className="font-bold text-slate-700 dark:text-slate-300">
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
                ? "border-slate-900 dark:border-white scale-110"
                : "border-transparent"
            }`}
            style={{ backgroundColor: hex }}
          />
        ))}
      </div>
    </div>
  </>
);
