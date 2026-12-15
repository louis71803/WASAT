import React from "react";
import { Database, RefreshCw, RotateCw, Save, Trash2 } from "lucide-react";

interface Props {
  indexedMessages: number;
  indexedDiaries: number;
  lastIndexedAt: string | null;
  saving: boolean;
  testing: boolean;
  reindexing: boolean;
  clearing: boolean;
  onTest: () => void;
  onReindex: (fullRebuild: boolean) => void;
  onClear: () => void;
}

export const SemanticMemoryActionsBar: React.FC<Props> = ({
  indexedMessages,
  indexedDiaries,
  lastIndexedAt,
  saving,
  testing,
  reindexing,
  clearing,
  onTest,
  onReindex,
  onClear,
}) => (
  <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100 dark:border-slate-800 text-xs">
    <div className="flex items-center gap-2 text-[11px] text-slate-500">
      <Database className="w-3.5 h-3.5 text-violet-500" />
      <span>
        已索引：對話 <strong>{indexedMessages}</strong> 筆 · 日記{" "}
        <strong>{indexedDiaries}</strong> 筆
        {lastIndexedAt ? ` · 最近更新 ${lastIndexedAt.slice(0, 16)}` : ""}
      </span>
    </div>

    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={onTest}
        disabled={testing}
        className="px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 font-bold flex items-center gap-1.5 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-50"
      >
        <RotateCw className={`w-3.5 h-3.5 ${testing ? "animate-spin" : ""}`} />
        <span>測試連線</span>
      </button>
      <button
        type="submit"
        disabled={saving}
        className="px-3 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold flex items-center gap-1.5 disabled:opacity-50"
      >
        <Save className="w-3.5 h-3.5" />
        <span>儲存設定</span>
      </button>
      <button
        type="button"
        onClick={() => onReindex(false)}
        disabled={reindexing}
        className="px-3 py-1.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white font-bold flex items-center gap-1.5 disabled:opacity-50"
      >
        <RefreshCw className={`w-3.5 h-3.5 ${reindexing ? "animate-spin" : ""}`} />
        <span>補建索引</span>
      </button>
      <button
        type="button"
        onClick={() => onReindex(true)}
        disabled={reindexing}
        className="px-3 py-1.5 rounded-xl border border-violet-300 dark:border-violet-700 text-violet-700 dark:text-violet-300 font-bold hover:bg-violet-50 dark:hover:bg-violet-950/40 disabled:opacity-50"
      >
        重建全部索引
      </button>
      <button
        type="button"
        onClick={onClear}
        disabled={clearing}
        className="px-2.5 py-1.5 rounded-xl border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-400 font-bold flex items-center gap-1 hover:bg-rose-50 dark:hover:bg-rose-950/40 disabled:opacity-50"
      >
        <Trash2 className="w-3.5 h-3.5" />
        <span>清空索引</span>
      </button>
    </div>
  </div>
);
