import React, { useEffect, useState } from "react";
import { Sparkles, X, ArrowRight } from "lucide-react";
import { useCubicStore } from "@/stores/useCubicStore";
import { useAppStore } from "@/stores/useAppStore";
import type { NavTab } from "@/components/layout/Navbar";

interface Props {
  activeTab: NavTab;
  onNavigateToAgent: () => void;
}

export const ProactiveToast: React.FC<Props> = ({
  activeTab,
  onNavigateToAgent,
}) => {
  const { featureProactiveEnabled } = useAppStore();
  const { lastNotifyAt, notifyPayload } = useCubicStore();
  const [visible, setVisible] = useState(false);

  const allowDisplay = featureProactiveEnabled || notifyPayload.level === "reminder";

  useEffect(() => {
    if (!allowDisplay || lastNotifyAt === 0 || activeTab === "agent") {
      setVisible(false);
      return;
    }
    setVisible(true);
    const timer = window.setTimeout(() => setVisible(false), 12000);
    return () => clearTimeout(timer);
  }, [lastNotifyAt, allowDisplay, activeTab]);

  if (!visible || !allowDisplay || activeTab === "agent") {
    return null;
  }

  return (
    <div className="fixed bottom-5 right-5 z-50 w-80 max-w-[calc(100vw-2.5rem)] rounded-2xl bg-white dark:bg-slate-900 border border-indigo-200 dark:border-indigo-800/80 shadow-2xl p-4 space-y-2.5 animate-in fade-in slide-in-from-bottom-4 duration-200">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-xl bg-indigo-600/10 text-indigo-600 dark:text-indigo-400 flex items-center justify-center shrink-0">
            <Sparkles className="w-4 h-4" />
          </div>
          <span className="text-xs font-extrabold text-slate-900 dark:text-slate-100 truncate">
            {notifyPayload.title || "生活助理訊息"}
          </span>
        </div>
        <button
          type="button"
          onClick={() => setVisible(false)}
          className="p-1 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>

      <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed line-clamp-3">
        {notifyPayload.message}
      </p>

      <div className="flex justify-end">
        <button
          type="button"
          onClick={() => {
            setVisible(false);
            onNavigateToAgent();
          }}
          className="px-3 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-[11px] font-bold flex items-center gap-1 shadow-sm"
        >
          <span>前往回覆</span>
          <ArrowRight className="w-3 h-3" />
        </button>
      </div>
    </div>
  );
};
