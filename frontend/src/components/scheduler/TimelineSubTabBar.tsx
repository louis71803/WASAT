import React from "react";
import { BarChart3, Calendar, CalendarCheck2, Sparkles } from "lucide-react";
import type { TimelineSubTab } from "@/utils/navigation";

interface TimelineSubTabBarProps {
  subTab: TimelineSubTab;
  onChange: (next: TimelineSubTab) => void;
}

const ITEMS: ReadonlyArray<{
  key: TimelineSubTab;
  label: string;
  Icon: React.FC<{ className?: string }>;
}> = [
  { key: "timeline", label: "時間線與番茄鐘", Icon: Calendar },
  { key: "weekly", label: "週回顧", Icon: CalendarCheck2 },
  { key: "reports", label: "月度回顧", Icon: BarChart3 },
  { key: "annual", label: "年度回顧", Icon: Sparkles },
];

export const TimelineSubTabBar: React.FC<TimelineSubTabBarProps> = ({ subTab, onChange }) => {
  return (
    <div className="flex flex-wrap items-center gap-1 p-1 bg-[#FFFDF9]/85 dark:bg-[#211E1B]/85 backdrop-blur-md border border-dashed border-[#DFD4C4] dark:border-[#3A342E] shadow-sm rounded-2xl text-xs font-bold">
      {ITEMS.map(({ key, label, Icon }) => {
        const active = subTab === key;
        return (
          <button
            key={key}
            type="button"
            onClick={() => onChange(key)}
            className={`flex items-center gap-1.5 px-2.5 xl:px-3.5 py-1.5 rounded-xl whitespace-nowrap transition ${
              active
                ? "bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
            }`}
          >
            <Icon className="w-3.5 h-3.5 shrink-0" />
            <span>{label}</span>
          </button>
        );
      })}
    </div>
  );
};
