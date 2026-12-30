import React, { useState } from "react";
import { Blocks, BookHeart, CalendarCheck, Flame } from "lucide-react";
import { settingsApi } from "@/api/settings";
import { useAppStore } from "@/stores/useAppStore";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface Props {
  embedded?: boolean;
  onUpdated?: () => void;
}

type ModuleKey =
  | "feature_habits_enabled"
  | "feature_diary_enabled"
  | "feature_reviews_enabled";

export const FeatureModulesPanel: React.FC<Props> = ({ embedded = false, onUpdated }) => {
  const {
    featureHabitsEnabled,
    featureDiaryEnabled,
    featureReviewsEnabled,
    syncFeatureToggles,
  } = useAppStore();
  const [busyKey, setBusyKey] = useState<ModuleKey | null>(null);

  const handleToggle = async (key: ModuleKey, nextVal: boolean) => {
    setBusyKey(key);
    try {
      const updated = await settingsApi.updateSettings({ [key]: nextVal });
      syncFeatureToggles(updated);
      onUpdated?.();
    } finally {
      setBusyKey(null);
    }
  };

  const modules: ReadonlyArray<{
    key: ModuleKey;
    label: string;
    checked: boolean;
    icon: React.ReactNode;
  }> = [
    {
      key: "feature_habits_enabled",
      label: "習慣追蹤與熱力圖",
      checked: featureHabitsEnabled,
      icon: <Flame className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F] shrink-0" />,
    },
    {
      key: "feature_diary_enabled",
      label: "個人日記與心境回顧",
      checked: featureDiaryEnabled,
      icon: <BookHeart className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D] shrink-0" />,
    },
    {
      key: "feature_reviews_enabled",
      label: "每月生活與收支總結報表",
      checked: featureReviewsEnabled,
      icon: <CalendarCheck className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0" />,
    },
  ];

  const content = (
    <div className="space-y-2">
      {!embedded && (
        <h2 className="text-sm font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
          <Blocks className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
          <span>生活模組開關</span>
        </h2>
      )}

      <div className="space-y-1.5">
        {modules.map((mod) => (
          <label
            key={mod.key}
            className="flex items-center justify-between gap-3 rounded-xl border border-[#E6DCCE] dark:border-[#3A342E] bg-[#FAF6F0]/75 dark:bg-[#211E1B] px-3.5 py-2.5 cursor-pointer transition-colors hover:border-[#D97757]/45 select-none"
          >
            <span className="flex items-center gap-2.5 min-w-0 text-xs font-bold text-[var(--wasat-text)]">
              {mod.icon}
              <span className="truncate">{mod.label}</span>
            </span>
            <input
              type="checkbox"
              checked={mod.checked}
              disabled={busyKey === mod.key}
              onChange={(e) => void handleToggle(mod.key, e.target.checked)}
              className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer shrink-0"
            />
          </label>
        ))}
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
