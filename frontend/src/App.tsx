import { useState, useEffect, useRef } from "react";
import { AmbientDotWave } from "./components/layout/AmbientDotWave";
import { Sidebar, type NavTab } from "./components/layout/Sidebar";
import { NotificationDrawer } from "./components/layout/NotificationDrawer";
import { ProactiveToast } from "./components/layout/ProactiveToast";
import { DashboardPage } from "./pages/DashboardPage";
import { AgentPage } from "./pages/AgentPage";
import { TimelinePage } from "./pages/TimelinePage";
import { HabitsPage } from "./pages/HabitsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { cubicWsClient } from "./api/cubicWs";
import { notificationsApi } from "./api/notifications";
import { presenceApi } from "./api/presence";
import { settingsApi } from "./api/settings";
import { useCubicStore } from "./stores/useCubicStore";
import { useAppStore } from "./stores/useAppStore";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>(() => {
    const params = new URLSearchParams(window.location.search);
    if (window.location.pathname.startsWith("/settings") || params.has("google_auth")) {
      return "settings";
    }
    return "dashboard";
  });
  const [drawerOpen, setDrawerOpen] = useState(false);
  const { setUpdate, setConnected, setUnreadCount, tickTtl } = useCubicStore();
  const { featureHabitsEnabled, setAppEnv, syncFeatureToggles } = useAppStore();
  const lastActivityRef = useRef<number>(Date.now());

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
    };
    window.addEventListener("mousemove", touch, { passive: true });
    window.addEventListener("keydown", touch, { passive: true });
    window.addEventListener("click", touch, { passive: true });

    const pingBrowserPresence = async () => {
      try {
        const status = await presenceApi.getStatus();
        if (!status.config.break_engine_enabled) return;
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

    const hbTimer = window.setInterval(() => {
      void pingBrowserPresence();
    }, 30000);
    return () => {
      clearInterval(hbTimer);
      window.removeEventListener("mousemove", touch);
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
          onTabChange={setActiveTab}
          onOpenNotifications={() => setDrawerOpen(true)}
        />
        <main className="wasat-shell flex-1 min-w-0 px-3 py-4 sm:px-5 md:px-7 md:py-6">
          {activeTab === "dashboard" && <DashboardPage />}
          {activeTab === "agent" && <AgentPage />}
          {activeTab === "timeline" && <TimelinePage />}
          {activeTab === "habits" && featureHabitsEnabled && <HabitsPage />}
          {activeTab === "settings" && <SettingsPage />}
        </main>
      </div>
      <NotificationDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} />
      <ProactiveToast />
    </div>
  );
}

export default App;
