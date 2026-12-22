import React, { useRef, useState } from "react";
import { Bell, Sparkles } from "lucide-react";
import { SidebarTooltip } from "@/components/layout/SidebarTooltip";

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
  const [imgLoaded, setImgLoaded] = useState(false);
  const [imgFailed, setImgFailed] = useState(false);
  const [hoverTarget, setHoverTarget] = useState<"avatar" | "bell" | null>(null);
  const [anchorRect, setAnchorRect] = useState<DOMRect | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const displayName = botName.trim() || "生活助理";
  const badgeText = unreadCount > 9 ? "9+" : String(unreadCount);

  const showTooltip = (target: "avatar" | "bell", el: HTMLElement | null) => {
    if (!collapsed && target === "avatar") return;
    if (!el) return;
    setAnchorRect(el.getBoundingClientRect());
    setHoverTarget(target);
  };

  const hideTooltip = () => {
    setHoverTarget(null);
  };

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
        {/* Avatar slot (prepped for M15C 3-layer eye-tracking WebP stack) */}
        <div className="relative shrink-0">
          <button
            type="button"
            onClick={onOpenAgent}
            onMouseEnter={(e) => showTooltip("avatar", e.currentTarget)}
            onMouseLeave={hideTooltip}
            onFocus={(e) => showTooltip("avatar", e.currentTarget)}
            onBlur={hideTooltip}
            aria-label={`進入${displayName}對話`}
            className={`relative w-11 h-11 rounded-full overflow-hidden flex items-center justify-center transition-all duration-200 focus:outline-none ${
              isActive
                ? "ring-2 ring-[#D97757] dark:ring-[#E88D6D] ring-offset-2 ring-offset-[var(--wasat-canvas)] shadow-md"
                : "ring-1 ring-[var(--wasat-border)] hover:ring-[#D97757]/70 dark:hover:ring-[#E88D6D]/70 hover:scale-[1.03] shadow-sm"
            }`}
          >
            {/* Elegant warm gradient badge fallback (zero hand-drawn SVG face) */}
            <span
              aria-hidden="true"
              className="absolute inset-0 bg-gradient-to-br from-[#EDA284] via-[#D97757] to-[#B95D3E] dark:from-[#E88D6D] dark:via-[#D06E4E] dark:to-[#964930] flex items-center justify-center"
            >
              <span className="absolute inset-1 rounded-full border border-white/25 animate-pulse" />
              <Sparkles className="w-5 h-5 text-white/95 drop-shadow-sm" strokeWidth={1.9} />
            </span>

            {!imgFailed && (
              <img
                src="/assets/avatar/default.webp"
                alt={displayName}
                onLoad={() => setImgLoaded(true)}
                onError={() => setImgFailed(true)}
                className={`relative z-10 w-full h-full object-cover transition-opacity duration-300 ${
                  imgLoaded ? "opacity-100" : "opacity-0"
                }`}
              />
            )}
          </button>

          {/* Top-right independent notification bell badge */}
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
            className={`absolute -top-1.5 -right-1.5 z-20 flex items-center justify-center rounded-full border-2 border-[var(--wasat-canvas)] transition-all duration-200 focus:outline-none ${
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
        </div>

        {/* Expanded label */}
        {!collapsed && (
          <button
            type="button"
            onClick={onOpenAgent}
            className="min-w-0 flex-1 text-left focus:outline-none"
          >
            <div className="text-xs font-extrabold text-[var(--wasat-text)] truncate">
              {displayName}
            </div>
            <div className="text-[11px] text-[var(--wasat-text-muted)] truncate">
              {unreadCount > 0 ? `${unreadCount} 則待處理提醒` : "點擊聊天與日記"}
            </div>
          </button>
        )}
      </div>

      <SidebarTooltip
        label={hoverTarget === "bell" ? "通知中心" : displayName}
        sublabel={
          hoverTarget === "bell"
            ? unreadCount > 0
              ? `${unreadCount} 則待處理`
              : "歷史紀錄"
            : "夥伴對話"
        }
        anchorRect={anchorRect}
        visible={hoverTarget !== null}
      />
    </div>
  );
};
