import React, { useRef, useState } from "react";
import { Bell } from "lucide-react";
import { SidebarTooltip } from "@/components/layout/SidebarTooltip";
import { formatPomodoroClock, useActivePomodoro } from "@/hooks/useActivePomodoro";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface Props {
  collapsed: boolean;
  isActive: boolean;
  botName: string;
  unreadCount: number;
  onOpenAgent: () => void;
  onOpenNotifications: () => void;
}

export const CompanionAvatarButton: React.FC<Props> = ({
  collapsed,
  isActive,
  botName,
  unreadCount,
  onOpenAgent,
  onOpenNotifications,
}) => {
  const stageDockedAt = useAvatarStore((s) => s.stageDockedAt);
  const setChatStageExpanded = useAvatarStore((s) => s.setChatStageExpanded);
  const applyPerformanceCue = useAvatarStore((s) => s.applyPerformanceCue);
  const pokeAvatar = useAvatarStore((s) => s.pokeAvatar);
  const pomodoro = useActivePomodoro();
  const [hoverTarget, setHoverTarget] = useState<"avatar" | "bell" | null>(null);
  const [anchorRect, setAnchorRect] = useState<DOMRect | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const displayName = botName.trim() || "生活助理";
  const badgeText = unreadCount > 9 ? "9+" : String(unreadCount);
  const inChatStage = stageDockedAt === "chat";

  const handleDockClick = () => {
    if (inChatStage) {
      onOpenNotifications();
      return;
    }
    if (isActive) {
      pokeAvatar();
      return;
    }
    applyPerformanceCue({ expression: "wink", motion: "Tilt", holdMs: 2600 });
    onOpenAgent();
  };

  const showTooltip = (target: "avatar" | "bell", el: HTMLElement | null) => {
    if (!collapsed && target === "avatar" && !(pomodoro.active && !inChatStage)) return;
    if (!el) return;
    setAnchorRect(el.getBoundingClientRect());
    setHoverTarget(target);
  };

  const hideTooltip = () => setHoverTarget(null);

  return (
    <div
      ref={containerRef}
      className={`group/companion relative flex items-center ${
        collapsed ? "justify-center" : "w-full"
      }`}
    >
      <div
        className={`relative flex items-center rounded-2xl transition-all duration-200 ${
          collapsed
            ? "p-1"
            : `w-full gap-3 px-2.5 py-2 ${
                isActive
                  ? "bg-wasat-accent-soft text-wasat-text shadow-sm"
                  : "hover:bg-wasat-surface/75 text-wasat-text"
              }`
        }`}
      >
        <div data-tour-id="sidebar-avatar-dock" className="relative shrink-0">
          <button
            type="button"
            data-avatar-anchor="sidebar-dock"
            onClick={handleDockClick}
            onMouseEnter={(e) => showTooltip("avatar", e.currentTarget)}
            onMouseLeave={hideTooltip}
            onFocus={(e) => showTooltip("avatar", e.currentTarget)}
            onBlur={hideTooltip}
            aria-label={
              inChatStage
                ? "開啟通知中心"
                : isActive
                ? `輕戳${displayName}互動`
                : `進入${displayName}對話`
            }
            className={`relative w-[46px] h-[46px] rounded-full flex items-center justify-center transition-all duration-200 focus:outline-none ${
              inChatStage
                ? "border-2 border-dashed border-[#D97757]/40 dark:border-[#E88D6D]/35 bg-[var(--wasat-accent-soft)]/55 text-[#D97757] dark:text-[#E88D6D] hover:border-[#D97757]/75"
                : isActive
                ? "ring-2 ring-[#D97757] dark:ring-[#E88D6D] ring-offset-2 ring-offset-[var(--wasat-canvas)] shadow-md"
                : "ring-1 ring-[var(--wasat-border)] hover:ring-[#D97757]/70 dark:hover:ring-[#E88D6D]/70 hover:scale-[1.03] shadow-sm"
            }`}
          >
            {inChatStage && (
              <Bell
                className={`w-4 h-4 ${unreadCount > 0 ? "wasat-bell-wiggle" : "opacity-75"}`}
                strokeWidth={2}
              />
            )}
          </button>

          {inChatStage ? (
            unreadCount > 0 && (
              <span
                aria-hidden="true"
                className="pointer-events-none absolute -top-1 -right-1 z-40 h-5 min-w-[20px] px-1 rounded-full border-2 border-[var(--wasat-canvas)] bg-[#D97757] dark:bg-[#E88D6D] text-white text-[9px] font-extrabold leading-none flex items-center justify-center shadow-sm"
              >
                {badgeText}
              </span>
            )
          ) : (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                hideTooltip();
                onOpenNotifications();
              }}
              onMouseEnter={(e) => {
                e.stopPropagation();
                showTooltip("bell", e.currentTarget);
              }}
              onMouseLeave={hideTooltip}
              aria-label={
                unreadCount > 0
                  ? `開啟通知中心，有 ${unreadCount} 則待處理通知`
                  : "開啟通知中心"
              }
              className={`absolute -top-1.5 -right-1.5 z-40 flex items-center justify-center rounded-full border-2 border-[var(--wasat-canvas)] transition-all duration-200 focus:outline-none ${
                unreadCount > 0
                  ? "h-6 min-w-[24px] px-1 gap-0.5 bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white shadow-md hover:scale-105"
                  : "w-5 h-5 bg-[var(--wasat-surface)]/90 text-[var(--wasat-text-muted)] opacity-55 group-hover/companion:opacity-100 hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:scale-110 shadow-sm"
              }`}
            >
              <Bell
                className={`shrink-0 ${
                  unreadCount > 0 ? "w-3 h-3 wasat-bell-wiggle" : "w-2.5 h-2.5"
                }`}
                strokeWidth={2.2}
              />
              {unreadCount > 0 && (
                <span className="text-[9px] font-extrabold leading-none tracking-tight">
                  {badgeText}
                </span>
              )}
            </button>
          )}
        </div>

        {!collapsed && (
          <div className="min-w-0 flex-1 text-left">
            <button
              type="button"
              onClick={handleDockClick}
              className="w-full text-left focus:outline-none"
            >
              <div className="text-xs font-extrabold text-[var(--wasat-text)] truncate">
                {displayName}
              </div>
              <div className="text-[11px] text-[var(--wasat-text-muted)] truncate">
                {unreadCount > 0
                  ? `${unreadCount} 則待處理提醒`
                  : inChatStage
                  ? "已在對話舞台陪伴中"
                  : isActive
                  ? "輕點頭像互動"
                  : "點擊聊天與日記"}
              </div>
            </button>
            {inChatStage && (
              <button
                type="button"
                onClick={() => setChatStageExpanded(false)}
                className="mt-0.5 text-[10px] font-bold text-[#D97757] dark:text-[#E88D6D] hover:underline focus:outline-none"
              >
                喚回側欄
              </button>
            )}
          </div>
        )}
      </div>

      <SidebarTooltip
        label={
          hoverTarget === "bell"
            ? "通知中心"
            : inChatStage
            ? "通知中心"
            : pomodoro.active
            ? pomodoro.status === "paused"
              ? `⏸ ${formatPomodoroClock(pomodoro.remainingSec)} · 已暫停`
              : `🍅 ${formatPomodoroClock(pomodoro.remainingSec)}`
            : displayName
        }
        sublabel={
          hoverTarget === "bell" || inChatStage
            ? unreadCount > 0
              ? `${unreadCount} 則待處理`
              : "歷史紀錄"
            : pomodoro.active
            ? pomodoro.taskTitle || displayName
            : isActive
            ? "輕戳互動"
            : "夥伴對話"
        }
        anchorRect={anchorRect}
        visible={hoverTarget !== null}
      />
    </div>
  );
};
