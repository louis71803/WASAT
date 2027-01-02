import React from "react";
import { CalendarDays, MessageCircleHeart } from "lucide-react";
import type { WeeklyNextItem } from "@/api/weeklyReview";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

interface WeeklyNextPreviewCardProps {
  weekId: string;
  personaName: string | null;
  nextWeekItems: WeeklyNextItem[];
  companionSummary: string;
  onDiscussInChat: () => void;
}

export const WeeklyNextPreviewCard: React.FC<WeeklyNextPreviewCardProps> = ({
  weekId,
  personaName,
  nextWeekItems,
  companionSummary,
  onDiscussInChat,
}) => {
  return (
    <WarmInteractiveCard glowTone="terracotta" padding="md">
      <div className="space-y-4 text-xs">
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 font-extrabold text-sm text-[var(--wasat-text)]">
            <CalendarDays className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
            <span>③ 🗓️ 下週硬仗預覽（未來 7 天）</span>
          </div>
          {nextWeekItems.length === 0 ? (
            <div className="p-3 rounded-xl border border-dashed border-[var(--wasat-border)] text-[11px] text-[var(--wasat-text-muted)]">
              未來 7 天目前還很空曠，沒有硬性行程或提醒。
            </div>
          ) : (
            <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
              {nextWeekItems.map((item) => {
                const when = (item.start_at || item.remind_at || "").slice(0, 16).replace("T", " ");
                return (
                  <div
                    key={item.id}
                    className="p-2.5 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/85 hover:border-[#D97757]/50 hover:bg-[#D97757]/[0.04] transition-colors flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <span className="font-bold text-[var(--wasat-text)] block truncate">
                        {item.title}
                      </span>
                      <span className="text-[10px] text-[var(--wasat-text-muted)]">
                        {item.kind === "schedule" ? "行程" : item.kind === "reminder" ? "提醒" : "待辦"} · {item.category}
                      </span>
                    </div>
                    <span className="font-mono text-[11px] text-[#C46344] dark:text-[#E88D6D] shrink-0">
                      {when}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="pt-3 border-t border-dashed border-[var(--wasat-border)] space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="font-extrabold text-sm text-[var(--wasat-text)]">
              💌 {personaName ? `${personaName}的` : "夥伴"}本週短評（{weekId}）
            </span>
          </div>
          <div className="p-3.5 rounded-2xl bg-[var(--wasat-surface-muted)]/45 border border-[var(--wasat-border)] leading-relaxed text-[var(--wasat-text)]">
            <SimpleMarkdown
              content={companionSummary || "點擊上方「重新整理本週草稿」，讓夥伴為這週寫一段溫暖短評。"}
            />
          </div>

          <button
            type="button"
            onClick={onDiscussInChat}
            className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-2xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm transition"
          >
            <MessageCircleHeart className="w-4 h-4" />
            <span>💬 帶著這週重點去聊天室討論</span>
          </button>
        </div>
      </div>
    </WarmInteractiveCard>
  );
};
