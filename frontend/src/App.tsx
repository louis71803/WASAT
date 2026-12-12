import { useState, useEffect } from "react";
import { Navbar, type NavTab } from "./components/layout/Navbar";
import { ProactiveToast } from "./components/layout/ProactiveToast";
import { DashboardPage } from "./pages/DashboardPage";
import { AgentPage } from "./pages/AgentPage";
import { TimelinePage } from "./pages/TimelinePage";
import { HabitsPage } from "./pages/HabitsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { cubicWsClient } from "./api/cubicWs";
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
  const { setUpdate, setConnected, tickTtl } = useCubicStore();
  const { featureHabitsEnabled, setAppEnv, syncFeatureToggles } = useAppStore();

  useEffect(() => {
    settingsApi
      .getHealth()
      .then((res) => setAppEnv(res.env))
      .catch(() => null);
    settingsApi
      .getSettings()
      .then((res) => syncFeatureToggles(res))
      .catch(() => null);
  }, [setAppEnv, syncFeatureToggles]);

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

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 transition-colors">
      <Navbar activeTab={activeTab} onTabChange={setActiveTab} />
      <main className="w-full">
        {activeTab === "dashboard" && <DashboardPage />}
        {activeTab === "agent" && <AgentPage />}
        {activeTab === "timeline" && <TimelinePage />}
        {activeTab === "habits" && featureHabitsEnabled && <HabitsPage />}
        {activeTab === "settings" && <SettingsPage />}
      </main>
      <ProactiveToast
        activeTab={activeTab}
        onNavigateToAgent={() => setActiveTab("agent")}
      />
    </div>
  );
}

export default App;
