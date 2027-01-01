import type { NavTab } from "@/components/layout/Sidebar";

export type TimelineSubTab = "timeline" | "reports" | "annual";
export type AgentSubTab = "chat" | "diary";

export interface AppRoute {
  tab: NavTab;
  timelineSub: TimelineSubTab;
  agentSub: AgentSubTab;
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
  if (params.has("google_auth")) {
    return { tab: "settings", timelineSub: "timeline", agentSub: "chat", isKnown: true };
  }

  const normalized = normalizePathname(pathname);
  switch (normalized) {
    case "/":
      return { tab: "dashboard", timelineSub: "timeline", agentSub: "chat", isKnown: true };
    case "/timeline":
      return { tab: "timeline", timelineSub: "timeline", agentSub: "chat", isKnown: true };
    case "/timeline/reports":
      return { tab: "timeline", timelineSub: "reports", agentSub: "chat", isKnown: true };
    case "/timeline/annual":
      return { tab: "timeline", timelineSub: "annual", agentSub: "chat", isKnown: true };
    case "/habits":
      return { tab: "habits", timelineSub: "timeline", agentSub: "chat", isKnown: true };
    case "/agent":
      return { tab: "agent", timelineSub: "timeline", agentSub: "chat", isKnown: true };
    case "/agent/diary":
      return { tab: "agent", timelineSub: "timeline", agentSub: "diary", isKnown: true };
    case "/settings":
      return { tab: "settings", timelineSub: "timeline", agentSub: "chat", isKnown: true };
    default:
      if (normalized.startsWith("/settings/")) {
        return { tab: "settings", timelineSub: "timeline", agentSub: "chat", isKnown: true };
      }
      return { tab: "dashboard", timelineSub: "timeline", agentSub: "chat", isKnown: false };
  }
}

export function buildAppPath(
  tab: NavTab,
  sub?: TimelineSubTab | AgentSubTab
): string {
  switch (tab) {
    case "dashboard":
      return "/";
    case "timeline":
      if (sub === "reports") return "/timeline/reports";
      if (sub === "annual") return "/timeline/annual";
      return "/timeline";
    case "habits":
      return "/habits";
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
