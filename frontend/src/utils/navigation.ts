import type { NavTab } from "@/components/layout/Sidebar";

export type TimelineSubTab = "timeline" | "weekly" | "reports" | "annual";
export type AgentSubTab = "chat" | "diary";
export type HabitsSubTab = "habits" | "goals";

export interface AppRoute {
  tab: NavTab;
  timelineSub: TimelineSubTab;
  agentSub: AgentSubTab;
  habitsSub: HabitsSubTab;
  isKnown: boolean;
}

function normalizePathname(pathname: string): string {
  const trimmed = pathname.trim();
  if (!trimmed || trimmed === "/") return "/";
  const collapsed = trimmed.replace(/\/+/g, "/").replace(/\/+$/, "");
  return (collapsed || "/").toLowerCase();
}

export function parseAppRoute(pathname: string, search = ""): AppRoute {
  const params = new URLSearchParams(search);
  const base = { timelineSub: "timeline" as TimelineSubTab, agentSub: "chat" as AgentSubTab, habitsSub: "habits" as HabitsSubTab };
  if (params.has("google_auth")) {
    return { ...base, tab: "settings", isKnown: true };
  }

  const normalized = normalizePathname(pathname);
  switch (normalized) {
    case "/":
      return { ...base, tab: "dashboard", isKnown: true };
    case "/timeline":
      return { ...base, tab: "timeline", isKnown: true };
    case "/timeline/weekly":
      return { ...base, tab: "timeline", timelineSub: "weekly", isKnown: true };
    case "/timeline/reports":
      return { ...base, tab: "timeline", timelineSub: "reports", isKnown: true };
    case "/timeline/annual":
      return { ...base, tab: "timeline", timelineSub: "annual", isKnown: true };
    case "/habits":
      return {
        ...base,
        tab: "habits",
        habitsSub: params.get("tab") === "goals" ? "goals" : "habits",
        isKnown: true,
      };
    case "/habits/goals":
      return { ...base, tab: "habits", habitsSub: "goals", isKnown: true };
    case "/agent":
      return { ...base, tab: "agent", isKnown: true };
    case "/agent/diary":
      return { ...base, tab: "agent", agentSub: "diary", isKnown: true };
    case "/settings":
      return { ...base, tab: "settings", isKnown: true };
    default:
      if (normalized.startsWith("/settings/")) {
        return { ...base, tab: "settings", isKnown: true };
      }
      return { ...base, tab: "dashboard", isKnown: false };
  }
}

export function buildAppPath(
  tab: NavTab,
  sub?: TimelineSubTab | AgentSubTab | HabitsSubTab
): string {
  switch (tab) {
    case "dashboard":
      return "/";
    case "timeline":
      if (sub === "weekly") return "/timeline/weekly";
      if (sub === "reports") return "/timeline/reports";
      if (sub === "annual") return "/timeline/annual";
      return "/timeline";
    case "habits":
      return sub === "goals" ? "/habits/goals" : "/habits";
    case "agent":
      return sub === "diary" ? "/agent/diary" : "/agent";
    case "settings":
      return "/settings";
  }
}

export function pushAppRoute(path: string, replace = false): void {
  if (typeof window === "undefined") return;
  const target = normalizePathname(path);
  const current = normalizePathname(window.location.pathname);
  if (current === target && !window.location.search) return;
  if (replace) {
    window.history.replaceState(null, "", target);
  } else if (current !== target) {
    window.history.pushState(null, "", target);
  }
}
