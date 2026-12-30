import { useState, useEffect, useRef } from "react";
import { AmbientDotWave } from "./components/layout/AmbientDotWave";
import { FloatingCompanionStage } from "./components/layout/FloatingCompanionStage";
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
import type { ModelRoleName } from "./api/modelRoles";
import { notificationsApi } from "./api/notifications";
import { presenceApi } from "./api/presence";
import { settingsApi } from "./api/settings";
import { applyPersonaAvatarIfBound } from "./components/agent/usePersonaSwitch";
import { useCubicStore } from "./stores/useCubicStore";
import { useAppStore } from "./stores/useAppStore";
import { useAvatarStore } from "./stores/useAvatarStore";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>(() => {
    const params = new URLSearchParams(window.location.search);
    if (window.location.pathname.startsWith("/settings") || params.has("google_auth")) {
      return "settings";
    }
    return "dashboard";
  });
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [settingsDefaultRole, setSettingsDefaultRole] = useState<ModelRoleName | null>(null);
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
  const initAvatarPacks = useAvatarStore((s) => s.initAvatarPacks);
  const lastActivityRef = useRef<number>(Date.now());
  const prevCubicStateRef = useRef(cubicState);
  const prevNotifyAtRef = useRef(lastNotifyAt);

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
        expression: expr,
        motion: "Tilt",
        loop: null,
        fx: {},
        outer_particle: "none",
        hold_ms: 5000,
        confidence: 0.8,
        source: "heuristic",
        latency_ms: 0,
      });
    }
  }, [lastNotifyAt, notifyPayload.avatar_mood]);

  useEffect(() => {
    settingsApi
      .getHealth()
      .then((res) => setAppEnv(res.env, res.firefly_target))
      .catch(() => null);
    settingsApi
      .getSettings()
      .then((res) => syncFeatureToggles(res))
      .catch(() => null);
  }, [setAppEnv, syncFeatureToggles]);

  useEffect(() => {
    notificationsApi
      .list("pending", 1)
      .then((res) => setUnreadCount(res.pending_count))
      .catch(() => null);
  }, [activeTab, setUnreadCount]);

  useEffect(() => {
    if (!featureHabitsEnabled && activeTab === "habits") {
      setActiveTab("dashboard");
    }
  }, [featureHabitsEnabled, activeTab]);

  useEffect(() => {
    cubicWsClient.connect(
      (update) => setUpdate(update),
      (conn) => setConnected(conn)
    );

    const ttlInterval = window.setInterval(() => {
      tickTtl();
    }, 1000);

    return () => {
      clearInterval(ttlInterval);
      cubicWsClient.disconnect();
    };
  }, [setUpdate, setConnected, tickTtl]);

  useEffect(() => {
    const touch = () => {
      lastActivityRef.current = Date.now();
      useAvatarStore.getState().setIdleStage("awake");
    };
    window.addEventListener("pointermove", touch, { passive: true });
    window.addEventListener("keydown", touch, { passive: true });
    window.addEventListener("click", touch, { passive: true });

    const checkIdleSleep = () => {
      const idleMin = (Date.now() - lastActivityRef.current) / 60000;
      const setIdle = useAvatarStore.getState().setIdleStage;
      if (idleMin >= 15) setIdle("sleepy_doze");
      else if (idleMin >= 10) setIdle("sleepy_yawn");
      else if (idleMin >= 5) setIdle("sleepy");
      else setIdle("awake");
    };

    const pingBrowserPresence = async () => {
      try {
        const status = await presenceApi.getStatus();
        if (!status.config.break_engine_enabled && !status.config.presence_host_enabled) return;
        const idleSec = Math.max(0, Math.floor((Date.now() - lastActivityRef.current) / 1000));
        await presenceApi.sendHeartbeat({
          device_id: "web-browser",
          os_type: "browser",
          idle_sec: idleSec,
          is_fullscreen: Boolean(document.fullscreenElement),
          source: "browser",
        });
      } catch {
        // ignore transient network failure
      }
    };

    const initialHbTimer = window.setTimeout(() => {
      void pingBrowserPresence();
    }, 1500);
    const sleepTimer = window.setInterval(checkIdleSleep, 15000);
    const hbTimer = window.setInterval(() => {
      void pingBrowserPresence();
    }, 25000);
    return () => {
      clearTimeout(initialHbTimer);
      clearInterval(sleepTimer);
      clearInterval(hbTimer);
      window.removeEventListener("pointermove", touch);
      window.removeEventListener("keydown", touch);
      window.removeEventListener("click", touch);
    };
  }, []);

  return (
    <div className="relative min-h-screen bg-[var(--wasat-canvas)] text-[var(--wasat-text)] transition-colors duration-200">
      <AmbientDotWave />
      <div className="relative z-10 flex min-h-screen">
        <Sidebar
          activeTab={activeTab}
          onTabChange={(tab) => {
            if (tab !== "settings") setSettingsDefaultRole(null);
            setActiveTab(tab);
          }}
          onOpenNotifications={() => setDrawerOpen(true)}
        />
        <main
          className={`wasat-shell flex-1 min-w-0 ${
            activeTab === "agent"
              ? "pl-2 pr-3 py-3 md:pl-3 md:pr-5 md:py-3.5"
              : "px-4 py-3.5 md:px-6 md:py-4"
          }`}
        >
          {activeTab === "dashboard" && <DashboardPage />}
          {activeTab === "agent" && (
            <AgentPage
              onOpenSettingsWorker={() => {
                setSettingsDefaultRole("worker");
                setActiveTab("settings");
              }}
            />
          )}
          {activeTab === "timeline" && <TimelinePage />}
          {activeTab === "habits" && featureHabitsEnabled && <HabitsPage />}
          {activeTab === "settings" && <SettingsPage defaultExpandedRole={settingsDefaultRole} />}
        </main>
        <FloatingCompanionStage activeTab={activeTab} />
      </div>
      <NotificationDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} />
      <ProactiveToast />
    </div>
  );
}

export default App;
