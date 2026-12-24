import React, { useState } from "react";
import { Blocks, Flame, Sparkles, CalendarCheck, BookHeart, MessagesSquare } from "lucide-react";
import { settingsApi } from "@/api/settings";
import { useAppStore } from "@/stores/useAppStore";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface Props {
  embedded?: boolean;
  onUpdated?: () => void;
}

export const FeatureModulesPanel: React.FC<Props> = ({ embedded = false, onUpdated }) => {
  const {
    featureHabitsEnabled,
    featureProactiveEnabled,
    featureReviewsEnabled,
    featureDiaryEnabled,
    chatBubbleSplitEnabled,
    syncFeatureToggles,
  } = useAppStore();
  const [busyKey, setBusyKey] = useState<string | null>(null);

  const handleToggle = async (
    key:
      | "feature_habits_enabled"
      | "feature_proactive_enabled"
      | "feature_reviews_enabled"
      | "feature_diary_enabled"
      | "chat_bubble_split_enabled",
    nextVal: boolean
  ) => {
    setBusyKey(key);
    try {
      const updated = await settingsApi.updateSettings({ [key]: nextVal });
      syncFeatureToggles(updated);
      onUpdated?.();
    } finally {
      setBusyKey(null);
    }
  };

  const content = (
    <div className="space-y-3.5">
      <div>
        {!embedded && (
          <h2 className="text-sm font-extrabold flex items-center gap-2">
            <Blocks className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            功能模組開關
          </h2>
        )}
        <p className="text-[11px] text-[var(--wasat-text-muted)]">
          自由啟用或隱藏生活擴充模組。關閉模組僅隱藏導覽頁籤與暫停背景排程，絕不刪除既有歷史資料。
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
        {/* Habits Toggle */}
        <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 flex flex-col justify-between gap-3">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2 font-bold">
              <Flame className="w-4 h-4 text-emerald-500 shrink-0" />
              <span>習慣追蹤與熱力圖</span>
            </div>
            <input
              type="checkbox"
              checked={featureHabitsEnabled}
              disabled={busyKey === "feature_habits_enabled"}
              onChange={(e) => handleToggle("feature_habits_enabled", e.target.checked)}
              className="w-4 h-4 rounded text-indigo-600 cursor-pointer"
            />
          </div>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            顯示「習慣追蹤」導覽頁籤，並將今日習慣打卡進度納入主動關懷上下文。
          </p>
        </div>

        {/* Proactive Companion Toggle */}
        <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 flex flex-col justify-between gap-3">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2 font-bold">
              <Sparkles className="w-4 h-4 text-amber-500 shrink-0" />
              <span>人設主動陪伴引擎</span>
            </div>
            <input
              type="checkbox"
              checked={featureProactiveEnabled}
              disabled={busyKey === "feature_proactive_enabled"}
              onChange={(e) => handleToggle("feature_proactive_enabled", e.target.checked)}
              className="w-4 h-4 rounded text-indigo-600 cursor-pointer"
            />
          </div>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            啟用依夥伴語氣生成的定期關懷，並自動推送至網頁通知中心與 HoloCubic。
          </p>
        </div>

        {/* Scheduled Reviews Toggle */}
        <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 flex flex-col justify-between gap-3">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2 font-bold">
              <CalendarCheck className="w-4 h-4 text-sky-500 shrink-0" />
              <span>日 / 週 / 月主動回顧</span>
            </div>
            <input
              type="checkbox"
              checked={featureReviewsEnabled}
              disabled={busyKey === "feature_reviews_enabled"}
              onChange={(e) => handleToggle("feature_reviews_enabled", e.target.checked)}
              className="w-4 h-4 rounded text-indigo-600 cursor-pointer"
            />
          </div>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            執行睡前記帳回顧與每週/每月生活與收支總結規則。
          </p>
        </div>

        {/* Diary Module Toggle */}
        <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 flex flex-col justify-between gap-3">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2 font-bold">
              <BookHeart className="w-4 h-4 text-rose-500 shrink-0" />
              <span>個人日記與心境回顧</span>
            </div>
            <input
              type="checkbox"
              checked={featureDiaryEnabled}
              disabled={busyKey === "feature_diary_enabled"}
              onChange={(e) => handleToggle("feature_diary_enabled", e.target.checked)}
              className="w-4 h-4 rounded text-indigo-600 cursor-pointer"
            />
          </div>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            在夥伴對話頁面左側開啟「日記」分頁，支援自由編輯、搜尋與月度心情回顧。
          </p>
        </div>

        {/* Multi-Bubble Chat Toggle */}
        <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40 flex flex-col justify-between gap-3">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2 font-bold">
              <MessagesSquare className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
              <span>對話分段氣泡模式</span>
            </div>
            <input
              type="checkbox"
              checked={chatBubbleSplitEnabled}
              disabled={busyKey === "chat_bubble_split_enabled"}
              onChange={(e) => handleToggle("chat_bubble_split_enabled", e.target.checked)}
              className="w-4 h-4 rounded text-indigo-600 cursor-pointer"
            />
          </div>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            讓夥伴以自然傳訊節奏將日常對話分成多顆短氣泡發送（表格與程式碼維持完整不切散）。
          </p>
        </div>
      </div>
    </div>
  );

  if (embedded) return content;

  return (
    <WarmInteractiveCard glowTone="terracotta" padding="md">
      {content}
    </WarmInteractiveCard>
  );
};
