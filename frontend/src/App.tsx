import { useState, useEffect, useRef } from "react";
import { AmbientDotWave } from "./components/layout/AmbientDotWave";
import { FloatingCompanionStage } from "./components/layout/FloatingCompanionStage";
import { MascotOverlay } from "./components/mascot/MascotOverlay";
import { SpotlightTour } from "./components/onboarding/SpotlightTour";
import { useDemoDirector } from "./components/onboarding/useDemoDirector";
import { Sidebar, type NavTab } from "./components/layout/Sidebar";
import { NotificationDrawer } from "./components/layout/NotificationDrawer";
import { ProactiveToast } from "./components/layout/ProactiveToast";
import { DashboardPage } from "./pages/DashboardPage";
import { AgentPage } from "./pages/AgentPage";
import { TimelinePage } from "./pages/TimelinePage";
import { HabitsPage } from "./pages/HabitsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { agentApi } from "./api/agent";
import { cubicWsClient } from "./api/cubicWs";
import { notificationsApi } from "./api/notifications";
import { settingsApi } from "./api/settings";
import { useAppNavigation } from "./hooks/useAppNavigation";
import { useBrowserPresenceHeartbeat } from "./hooks/useBrowserPresenceHeartbeat";
import { applyPersonaAvatarIfBound } from "./components/agent/usePersonaSwitch";
import { useCubicStore } from "./stores/useCubicStore";
import { useAppStore } from "./stores/useAppStore";
import { useAvatarStore } from "./stores/useAvatarStore";
import { useOnboardingDemoStore } from "./stores/useOnboardingDemoStore";
import { useOnboardingStore } from "./stores/useOnboardingStore";
import { buildAppPath, pushAppRoute } from "./utils/navigation";

export function App() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const {
    state: cubicState,
    breakPayload,
    notifyPayload,
    lastNotifyAt,
    setUpdate,
    setConnected,
    setUnreadCount,
    tickTtl,
  } = useCubicStore();
  const { featureHabitsEnabled, setAppEnv, syncFeatureToggles } = useAppStore();
  const demoActive = useOnboardingDemoStore((s) => s.active);
  const demoHighlightTarget = useOnboardingDemoStore((s) => s.highlightTarget);
  const demoSecondaryTarget = useOnboardingDemoStore((s) => s.secondaryHighlightTarget);
  const initAvatarPacks = useAvatarStore((s) => s.initAvatarPacks);
  const prevCubicStateRef = useRef(cubicState);
  const prevNotifyAtRef = useRef(lastNotifyAt);
  useBrowserPresenceHeartbeat();

  const nav = useAppNavigation(featureHabitsEnabled, demoActive);

  useEffect(() => {
    void (async () => {
      await initAvatarPacks();
      const personas = await agentApi.getPersonas().catch(() => []);
      const active = personas.find((p) => p.is_active) ?? personas[0];
      if (active?.avatar_pack_id && useAvatarStore.getState().selectedPackId !== "none") {
        applyPersonaAvatarIfBound(active.avatar_pack_id);
      }
    })();
  }, [initAvatarPacks]);

  useEffect(() => {
    if (cubicState === "BREAK_COMPANION" && prevCubicStateRef.current !== "BREAK_COMPANION") {
      const motion =
        breakPayload.avatar_action === "drink_water" || breakPayload.avatar_action === "stretch"
          ? "Nod"
          : "Tilt";
      useAvatarStore.getState().triggerMotion(motion);
    }
    prevCubicStateRef.current = cubicState;
  }, [cubicState, breakPayload.avatar_action]);

  useEffect(() => {
    if (lastNotifyAt > 0 && lastNotifyAt !== prevNotifyAtRef.current) {
      prevNotifyAtRef.current = lastNotifyAt;
      const rawMood = notifyPayload.avatar_mood.trim();
      const expr = !rawMood || rawMood.toLowerCase() === "happy" ? "laugh" : rawMood;
      useAvatarStore.getState().applyServerAvatarCue({
        expression: expr, motion: "Tilt", loop: null, fx: {}, outer_particle: "none",
        hold_ms: 5000, confidence: 0.8, source: "heuristic", latency_ms: 0,
      });
    }
  }, [lastNotifyAt, notifyPayload.avatar_mood]);

  useEffect(() => {
    settingsApi.getHealth().then((res) => setAppEnv(res.env, res.firefly_target)).catch(() => null);
    settingsApi.getSettings().then((res) => syncFeatureToggles(res)).catch(() => null);
    settingsApi
      .listProviders()
      .then((list) => {
        const configured = list.filter(
          (p) =>
            !(
              p.name === "Default Provider" &&
              !p.api_key_masked.trim() &&
              p.base_url.trim() === "https://api.openai.com/v1"
            )
        ).length;
        useOnboardingStore.getState().evaluateInitialOnboarding(configured);
      })
      .catch(() => null);
  }, [setAppEnv, syncFeatureToggles]);

  useEffect(() => {
    notificationsApi.list("pending", 1).then((res) => setUnreadCount(res.pending_count)).catch(() => null);
  }, [nav.activeTab, setUnreadCount]);

  useEffect(() => {
    cubicWsClient.connect((update) => setUpdate(update), (conn) => setConnected(conn));
    const ttlInterval = window.setInterval(() => tickTtl(), 1000);
    return () => {
      clearInterval(ttlInterval);
      cubicWsClient.disconnect();
    };
  }, [setUpdate, setConnected, tickTtl]);

  const { startDemo, stopDemo, nextAct } = useDemoDirector({
    onNavigateTab: nav.navigateTab,
    onForceAgentChat: () => nav.setAgentSubTab("chat"),
    onForceTimelineMain: () => nav.setTimelineSubTab("timeline"),
    onForceHabitsMain: () => nav.setHabitsSubTab("habits"),
  });

  const handleSelectTab = (tab: NavTab) => {
    if (demoActive) stopDemo(false);
    nav.navigateTab(tab);
  };

  return (
    <div className="relative min-h-screen bg-[var(--wasat-canvas)] text-[var(--wasat-text)] transition-colors duration-200">
      <AmbientDotWave />
      <div className="relative z-10 flex min-h-screen">
        <Sidebar
          activeTab={nav.activeTab}
          onTabChange={handleSelectTab}
          onOpenNotifications={() => setDrawerOpen(true)}
        />
        <main
          className={`wasat-shell flex-1 min-w-0 ${
            nav.activeTab === "agent"
              ? "pl-2 pr-3 py-3 md:pl-3 md:pr-5 md:py-3.5"
              : "px-4 py-3.5 md:px-6 md:py-4"
          }`}
        >
          {nav.activeTab === "dashboard" && <DashboardPage />}
          {nav.activeTab === "agent" && (
            <AgentPage
              subTab={nav.agentSubTab}
              onSubTabChange={(next) => {
                nav.setAgentSubTab(next);
                pushAppRoute(buildAppPath("agent", next));
              }}
              onOpenSettingsWorker={nav.openSettingsWorker}
            />
          )}
          {nav.activeTab === "timeline" && (
            <TimelinePage
              subTab={nav.timelineSubTab}
              onSubTabChange={(next) => {
                nav.setTimelineSubTab(next);
                pushAppRoute(buildAppPath("timeline", next));
              }}
              onOpenGoalsDashboard={nav.openGoalsDashboard}
              onOpenAgentChat={nav.openAgentChat}
            />
          )}
          {nav.activeTab === "habits" && (featureHabitsEnabled || demoActive) && (
            <HabitsPage
              subTab={nav.habitsSubTab}
              onSubTabChange={(next) => {
                nav.setHabitsSubTab(next);
                pushAppRoute(buildAppPath("habits", next));
              }}
            />
          )}
          {nav.activeTab === "settings" && <SettingsPage defaultExpandedRole={nav.settingsDefaultRole} />}
        </main>
        <FloatingCompanionStage activeTab={nav.activeTab} />
        <MascotOverlay activeTab={nav.activeTab} />
      </div>
      <NotificationDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} />
      <ProactiveToast />
      <SpotlightTour
        activeTab={nav.activeTab}
        onNavigateTab={nav.navigateTab}
        demoActive={demoActive}
        demoHighlightTarget={demoHighlightTarget}
        demoSecondaryTarget={demoSecondaryTarget}
        onStartDemo={startDemo}
        onNextDemoAct={nextAct}
        onStopDemo={stopDemo}
      />
    </div>
  );
}

export default App;
