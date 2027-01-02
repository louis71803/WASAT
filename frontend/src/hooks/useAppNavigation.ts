import { useEffect, useState } from "react";
import type { NavTab } from "@/components/layout/Sidebar";
import type { ModelRoleName } from "@/api/modelRoles";
import {
  buildAppPath,
  parseAppRoute,
  pushAppRoute,
  type AgentSubTab,
  type HabitsSubTab,
  type TimelineSubTab,
} from "@/utils/navigation";

export function useAppNavigation(featureHabitsEnabled: boolean, demoActive: boolean) {
  const initialRoute = parseAppRoute(window.location.pathname, window.location.search);
  const [activeTab, setActiveTab] = useState<NavTab>(initialRoute.tab);
  const [timelineSubTab, setTimelineSubTab] = useState<TimelineSubTab>(initialRoute.timelineSub);
  const [agentSubTab, setAgentSubTab] = useState<AgentSubTab>(initialRoute.agentSub);
  const [habitsSubTab, setHabitsSubTab] = useState<HabitsSubTab>(initialRoute.habitsSub);
  const [settingsDefaultRole, setSettingsDefaultRole] = useState<ModelRoleName | null>(null);

  useEffect(() => {
    const parsed = parseAppRoute(window.location.pathname, window.location.search);
    if (!parsed.isKnown) pushAppRoute("/", true);
    const onPopState = () => {
      const next = parseAppRoute(window.location.pathname, window.location.search);
      setActiveTab(next.tab);
      if (next.tab === "timeline") setTimelineSubTab(next.timelineSub);
      if (next.tab === "agent") setAgentSubTab(next.agentSub);
      if (next.tab === "habits") setHabitsSubTab(next.habitsSub);
      if (!next.isKnown) pushAppRoute("/", true);
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    if (!featureHabitsEnabled && !demoActive && activeTab === "habits") {
      pushAppRoute("/", true);
      setActiveTab("dashboard");
    }
  }, [featureHabitsEnabled, demoActive, activeTab]);

  const navigateTab = (tab: NavTab) => {
    if (tab !== "settings") setSettingsDefaultRole(null);
    const sub =
      tab === "timeline"
        ? timelineSubTab
        : tab === "agent"
        ? agentSubTab
        : tab === "habits"
        ? habitsSubTab
        : undefined;
    pushAppRoute(buildAppPath(tab, sub));
    setActiveTab(tab);
  };

  const openAgentChat = () => {
    setAgentSubTab("chat");
    pushAppRoute(buildAppPath("agent", "chat"));
    setActiveTab("agent");
  };

  const openGoalsDashboard = () => {
    setHabitsSubTab("goals");
    pushAppRoute(buildAppPath("habits", "goals"));
    setActiveTab("habits");
  };

  const openSettingsWorker = () => {
    setSettingsDefaultRole("worker");
    pushAppRoute("/settings");
    setActiveTab("settings");
  };

  return {
    activeTab,
    timelineSubTab,
    agentSubTab,
    habitsSubTab,
    settingsDefaultRole,
    setTimelineSubTab,
    setAgentSubTab,
    setHabitsSubTab,
    navigateTab,
    openAgentChat,
    openGoalsDashboard,
    openSettingsWorker,
  };
}
