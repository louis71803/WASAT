import React, { useEffect, useState } from "react";
import { LayoutDashboard, MessageSquareText, CalendarRange, Flame, Settings, Sun, Moon, Bell } from "lucide-react";
import { useAppStore } from "@/stores/useAppStore";
import { useCubicStore } from "@/stores/useCubicStore";
import { settingsApi, type HealthResponse } from "@/api/settings";
import { notificationsApi } from "@/api/notifications";
import { NotificationDrawer } from "@/components/layout/NotificationDrawer";

export type NavTab = "dashboard" | "agent" | "timeline" | "habits" | "settings";

interface Props {
  activeTab: NavTab;
  onTabChange: (tab: NavTab) => void;
}

export const Navbar: React.FC<Props> = ({ activeTab, onTabChange }) => {
  const { darkMode, toggleDarkMode, featureHabitsEnabled, setAppEnv } = useAppStore();
  const { connected, unreadCount, setUnreadCount } = useCubicStore();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    settingsApi
      .getHealth()
      .then((res) => {
        setHealth(res);
        setAppEnv(res.env);
      })
      .catch(() => null);
    notificationsApi
      .list("pending", 1)
      .then((res) => setUnreadCount(res.pending_count))
      .catch(() => null);
  }, [activeTab, setAppEnv, setUnreadCount]);

  const isProd = health?.env === "production";
  const envBadgeLabel = health
    ? `${isProd ? "PROD" : "DEV"}${health.firefly_target ? ` · ${health.firefly_target}` : ""}`
    : "Phase 1 MVP";

  const navItems = [
    { id: "dashboard" as const, label: "總覽儀表板", icon: LayoutDashboard },
    { id: "agent" as const, label: "生活助理 (Agent)", icon: MessageSquareText },
    { id: "timeline" as const, label: "時間線 & 專注", icon: CalendarRange },
    ...(featureHabitsEnabled
      ? [{ id: "habits" as const, label: "習慣追蹤", icon: Flame }]
      : []),
    { id: "settings" as const, label: "系統設定", icon: Settings },
  ];

  return (
    <header className="sticky top-0 z-40 w-full border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center justify-between h-16">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-indigo-600 to-sky-400 flex items-center justify-center text-white font-extrabold text-base shadow-md shadow-indigo-500/20">
            W
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-extrabold text-base tracking-tight text-slate-900 dark:text-slate-100 font-mono">
                W.A.S.A.T.
              </span>
              <span
                title="目前連線之後端環境與 Firefly III 目標位址"
                className={`text-[10px] px-2 py-0.5 rounded-full font-bold font-mono border ${
                  isProd
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/70 dark:text-emerald-300 dark:border-emerald-800"
                    : "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/70 dark:text-amber-300 dark:border-amber-800"
                }`}
              >
                {envBadgeLabel}
              </span>
            </div>
            <p className="text-[10px] text-slate-500 dark:text-slate-400">
              Workflow, Accounting & Ambient Terminal
            </p>
          </div>
        </div>

        {/* Tab Navigation */}
        <nav className="flex items-center gap-1 sm:gap-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onTabChange(item.id)}
                className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs sm:text-sm font-semibold transition-all ${
                  isActive
                    ? "bg-indigo-50 dark:bg-indigo-950/70 text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-800/60 shadow-sm"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800/60"
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Right Controls: Notification Center, Terminal Ping & Dark Mode */}
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            title="開啟獨立通知中心"
            className="relative flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-xs font-bold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800 transition-colors"
          >
            <Bell className="w-4 h-4 text-indigo-500" />
            <span className="hidden lg:inline">通知</span>
            {unreadCount > 0 && (
              <span className="min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-extrabold flex items-center justify-center leading-none">
                {unreadCount > 99 ? "99+" : unreadCount}
              </span>
            )}
          </button>

          <div
            title={connected ? "Cubic WebSocket 連線正常" : "Cubic WebSocket 連線中斷"}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950"
          >
            <span
              className={`w-2 h-2 rounded-full ${
                connected ? "bg-emerald-500 shadow-[0_0_6px_rgba(16,185,129,0.8)]" : "bg-rose-500 animate-pulse"
              }`}
            />
            <span className="hidden md:inline text-slate-600 dark:text-slate-400">
              {connected ? "Cubic Live" : "Cubic Offline"}
            </span>
          </div>

          <button
            onClick={toggleDarkMode}
            title="切換深淺色外觀"
            className="p-2 rounded-xl text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800 transition-colors"
          >
            {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
          </button>
        </div>
      </div>
      <NotificationDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} />
    </header>
  );
};
