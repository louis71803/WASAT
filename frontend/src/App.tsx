import { useState } from "react";
import { Navbar, type NavTab } from "./components/layout/Navbar";
import { DashboardPage } from "./pages/DashboardPage";
import { AgentPage } from "./pages/AgentPage";
import { TimelinePage } from "./pages/TimelinePage";
import { SettingsPage } from "./pages/SettingsPage";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("dashboard");

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 transition-colors">
      <Navbar activeTab={activeTab} onTabChange={setActiveTab} />
      <main className="w-full">
        {activeTab === "dashboard" && <DashboardPage />}
        {activeTab === "agent" && <AgentPage />}
        {activeTab === "timeline" && <TimelinePage />}
        {activeTab === "settings" && <SettingsPage />}
      </main>
    </div>
  );
}

export default App;
