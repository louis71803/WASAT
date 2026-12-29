import React, { useState } from "react";
import {
  LayoutGrid,
  CalendarClock,
  Flame,
  Settings,
  PanelLeftClose,
  type LucideIcon,
} from "lucide-react";
import { useAppStore } from "@/stores/useAppStore";
import { useCubicStore } from "@/stores/useCubicStore";
import { SidebarTooltip } from "@/components/layout/SidebarTooltip";
import { CompanionAvatarButton } from "@/components/layout/CompanionAvatarButton";

export type NavTab = "dashboard" | "agent" | "timeline" | "habits" | "settings";

interface NavItemDef {
  id: Exclude<NavTab, "agent" | "settings">;
  label: string;
  icon: LucideIcon;
}

interface Props {
  activeTab: NavTab;
  onTabChange: (tab: NavTab) => void;
  onOpenNotifications: () => void;
}

const COLLAPSE_STORAGE_KEY = "wasat_sidebar_collapsed";

function readInitialCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSE_STORAGE_KEY) === "true";
  } catch {
    return false;
  }
}

export const Sidebar: React.FC<Props> = ({
  activeTab,
  onTabChange,
  onOpenNotifications,
}) => {
  const { appEnv, botName, featureHabitsEnabled } = useAppStore();
  const { unreadCount } = useCubicStore();
  const [collapsed, setCollapsed] = useState<boolean>(readInitialCollapsed);
  const [tooltip, setTooltip] = useState<{ label: string; rect: DOMRect } | null>(null);

  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(COLLAPSE_STORAGE_KEY, String(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
    setTooltip(null);
  };

  const showHoverTip = (label: string, el: HTMLElement) => {
    if (!collapsed) return;
    setTooltip({ label, rect: el.getBoundingClientRect() });
  };

  const clearHoverTip = () => setTooltip(null);

  const primaryItems: NavItemDef[] = [
    { id: "dashboard", label: "總覽", icon: LayoutGrid },
    { id: "timeline", label: "時間線", icon: CalendarClock },
    ...(featureHabitsEnabled
      ? [{ id: "habits" as const, label: "習慣追蹤", icon: Flame }]
      : []),
  ];

  const isDev = appEnv === "development";

  return (
    <aside
      aria-label="主導覽側邊欄"
      className={`relative z-30 h-screen sticky top-0 shrink-0 flex flex-col justify-between py-4 px-3 select-none bg-transparent transition-[width] duration-200 ease-out ${
        collapsed ? "w-[72px]" : "w-[216px]"
      }`}
    >
      {/* Top: Brand + Primary Navigation */}
      <div className="flex flex-col gap-5">
        {/* Brand Header & Collapse Toggle */}
        <div
          className={`flex items-center ${
            collapsed ? "flex-col gap-1.5" : "justify-between px-1.5"
          }`}
        >
          <button
            type="button"
            onClick={collapsed ? toggleCollapsed : () => onTabChange("dashboard")}
            onMouseEnter={(e) => showHoverTip("展開側邊欄", e.currentTarget)}
            onMouseLeave={clearHoverTip}
            className="flex items-center gap-2.5 group focus:outline-none"
            aria-label={collapsed ? "展開側邊欄" : "回到總覽"}
          >
            <span className="w-10 h-10 rounded-2xl bg-gradient-to-br from-[#E28564] to-[#C46344] text-white font-extrabold text-base flex items-center justify-center shadow-md shadow-[#D97757]/25 group-hover:scale-[1.03] transition-transform shrink-0">
              W
            </span>
            {!collapsed && (
              <div className="flex flex-col items-start leading-tight min-w-0">
                <div className="flex items-center gap-1.5">
                  <span className="font-extrabold text-sm tracking-tight font-mono text-[var(--wasat-text)]">
                    W.A.S.A.T.
                  </span>
                  {isDev && (
                    <span className="text-[9px] px-1.5 py-0.5 rounded-full font-bold font-mono bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30">
                      DEV
                    </span>
                  )}
                </div>
                <span className="text-[10px] text-[var(--wasat-text-muted)]">
                  溫暖生活夥伴
                </span>
              </div>
            )}
          </button>

          {collapsed ? (
            isDev ? (
              <span className="text-[9px] px-1.5 py-0.5 rounded-full font-bold font-mono bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30">
                DEV
              </span>
            ) : null
          ) : (
            <button
              type="button"
              onClick={toggleCollapsed}
              title="收合側邊欄"
              aria-label="收合側邊欄"
              className="p-1.5 rounded-xl text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface)]/80 transition-colors"
            >
              <PanelLeftClose className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Primary Nav List */}
        <nav className="flex flex-col gap-1.5" aria-label="主要頁面">
          {primaryItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onTabChange(item.id)}
                onMouseEnter={(e) => showHoverTip(item.label, e.currentTarget)}
                onMouseLeave={clearHoverTip}
                onFocus={(e) => showHoverTip(item.label, e.currentTarget)}
                onBlur={clearHoverTip}
                aria-current={isActive ? "page" : undefined}
                className={`flex items-center rounded-2xl text-sm font-bold transition-all duration-150 focus:outline-none ${
                  collapsed
                    ? "w-11 h-11 mx-auto justify-center"
                    : "w-full gap-3 px-3.5 py-2.5"
                } ${
                  isActive
                    ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm ring-1 ring-[var(--wasat-border)]"
                    : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface)]/70"
                }`}
              >
                <Icon className="w-[19px] h-[19px] shrink-0" strokeWidth={isActive ? 2.2 : 1.9} />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Breathing Space */}
      <div className="flex-1" />

      {/* Bottom: Settings & Companion Avatar */}
      <div className="flex flex-col gap-2">
        <button
          type="button"
          onClick={() => onTabChange("settings")}
          onMouseEnter={(e) => showHoverTip("設定", e.currentTarget)}
          onMouseLeave={clearHoverTip}
          onFocus={(e) => showHoverTip("設定", e.currentTarget)}
          onBlur={clearHoverTip}
          aria-current={activeTab === "settings" ? "page" : undefined}
          className={`flex items-center transition-all duration-150 focus:outline-none ${
            collapsed
              ? "w-11 h-11 mx-auto justify-center rounded-full"
              : "w-full gap-3 px-3.5 py-2.5 rounded-2xl text-sm font-bold"
          } ${
            activeTab === "settings"
              ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm ring-1 ring-[var(--wasat-border)]"
              : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface)]/75"
          }`}
        >
          <Settings className="w-[19px] h-[19px] shrink-0" strokeWidth={activeTab === "settings" ? 2.2 : 1.9} />
          {!collapsed && <span className="truncate">設定</span>}
        </button>

        <CompanionAvatarButton
          collapsed={collapsed}
          isActive={activeTab === "agent"}
          botName={botName}
          unreadCount={unreadCount}
          onOpenAgent={() => onTabChange("agent")}
          onOpenNotifications={onOpenNotifications}
        />
      </div>

      <SidebarTooltip
        label={tooltip?.label ?? ""}
        anchorRect={tooltip?.rect ?? null}
        visible={collapsed && tooltip !== null}
      />
    </aside>
  );
};
