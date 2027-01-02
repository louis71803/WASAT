import React, { useState } from "react";
import { Flame, Target } from "lucide-react";
import { HabitsMainTab } from "@/components/habits/HabitsMainTab";
import { GoalTrackingTab } from "@/components/goals/GoalTrackingTab";
import { buildAppPath, pushAppRoute, type HabitsSubTab } from "@/utils/navigation";

interface HabitsPageProps {
  subTab?: HabitsSubTab;
  onSubTabChange?: (next: HabitsSubTab) => void;
}

export const HabitsPage: React.FC<HabitsPageProps> = ({
  subTab: controlledSubTab,
  onSubTabChange,
}) => {
  const [localSubTab, setLocalSubTab] = useState<HabitsSubTab>(controlledSubTab ?? "habits");
  const subTab: HabitsSubTab = controlledSubTab ?? localSubTab;

  const handleSubTabChange = (next: HabitsSubTab) => {
    setLocalSubTab(next);
    if (onSubTabChange) onSubTabChange(next);
    else pushAppRoute(buildAppPath("habits", next));
  };

  return (
    <div className="max-w-[1440px] mx-auto space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-4 px-1">
        <div>
          <h1 className="text-xl md:text-2xl font-bold tracking-tight text-[var(--wasat-text)]">
            {subTab === "goals" ? "年度目標追蹤（母子目標樹）" : "習慣追蹤 & 成長筆記庫"}
          </h1>
          <p className="text-xs text-[var(--wasat-text-muted)] mt-0.5">
            {subTab === "goals"
              ? "以 6 大領域 × 3 種性質收斂為母目標＋子行動樹，與月度／年度回顧共用單一真相來源"
              : "支援有限總量動態配速、兩層打卡保連勝、Markdown 心得筆記與成長統計曲線"}
          </p>
        </div>

        <div className="flex items-center gap-1 p-1 rounded-2xl bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md border border-dashed border-[#DFD4C4] dark:border-[#3A342E] text-xs font-bold">
          <button
            type="button"
            onClick={() => handleSubTabChange("habits")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl transition ${
              subTab === "habits"
                ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            }`}
          >
            <Flame className="w-3.5 h-3.5" />
            <span>習慣與熱力圖</span>
          </button>
          <button
            type="button"
            onClick={() => handleSubTabChange("goals")}
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl transition ${
              subTab === "goals"
                ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] shadow-sm"
                : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            }`}
          >
            <Target className="w-3.5 h-3.5" />
            <span>目標追蹤</span>
          </button>
        </div>
      </header>

      {subTab === "goals" ? <GoalTrackingTab /> : <HabitsMainTab />}
    </div>
  );
};
