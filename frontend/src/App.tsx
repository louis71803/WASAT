import { useState, useEffect } from "react";
import { Navbar, type NavTab } from "./components/layout/Navbar";
import { DashboardPage } from "./pages/DashboardPage";
import { AgentPage } from "./pages/AgentPage";
import { TimelinePage } from "./pages/TimelinePage";
import { HabitsPage } from "./pages/HabitsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { cubicWsClient } from "./api/cubicWs";
import { useCubicStore } from "./stores/useCubicStore";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("dashboard");
  const { setUpdate, setConnected, tickTtl } = useCubicStore();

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
        {activeTab === "habits" && <HabitsPage />}
        {activeTab === "settings" && <SettingsPage />}
      </main>
    </div>
  );
}

export default App;
