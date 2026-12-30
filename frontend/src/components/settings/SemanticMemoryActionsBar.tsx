import React from "react";
import { RefreshCw, Save, Trash2 } from "lucide-react";

interface Props {
  indexedMessages: number;
  indexedDiaries: number;
  sqliteVecAvailable: boolean;
  saving: boolean;
  reindexing: boolean;
  clearing: boolean;
  onReindex: (fullRebuild: boolean) => void;
  onClear: () => void;
}

export const SemanticMemoryActionsBar: React.FC<Props> = ({
  indexedMessages,
  indexedDiaries,
  sqliteVecAvailable,
  saving,
  reindexing,
  clearing,
  onReindex,
  onClear,
}) => (
  <div className="flex flex-wrap items-center justify-between gap-3 pt-2.5 border-t border-dashed border-[#E6DCCE] dark:border-[#3A342E] text-xs">
    <div className="flex flex-wrap items-center gap-2 text-[11px] text-[var(--wasat-text-muted)]">
      <span>
        已索引 <strong className="text-[var(--wasat-text)]">{indexedMessages}</strong> 對話 ·{" "}
        <strong className="text-[var(--wasat-text)]">{indexedDiaries}</strong> 日記
      </span>
      <span
        className={`text-[10px] px-2 py-0.5 rounded-full font-bold border ${
          sqliteVecAvailable
            ? "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800"
            : "bg-[#EFEAE0] text-[#7D6857] border-[#DFD4C4] dark:bg-[#2E2925] dark:text-[#C5B4A3] dark:border-[#3A342E]"
        }`}
      >
        {sqliteVecAvailable ? "高速向量引擎" : "內建向量引擎"}
      </span>
    </div>

    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={() => onReindex(false)}
        disabled={reindexing}
        className="px-3 py-1.5 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#26221F] hover:bg-[#F5EFE6] dark:hover:bg-[#2E2925] text-[var(--wasat-text)] text-[11px] font-bold flex items-center gap-1.5 disabled:opacity-50 transition-colors"
      >
        <RefreshCw className={`w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] ${reindexing ? "animate-spin" : ""}`} />
        <span>補建索引</span>
      </button>

      <button
        type="button"
        onClick={() => onReindex(true)}
        disabled={reindexing}
        className="px-3 py-1.5 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#26221F] hover:bg-[#F5EFE6] dark:hover:bg-[#2E2925] text-[var(--wasat-text)] text-[11px] font-bold disabled:opacity-50 transition-colors"
      >
        重建
      </button>

      <button
        type="button"
        onClick={onClear}
        disabled={clearing}
        className="px-2.5 py-1.5 rounded-xl border border-rose-200 dark:border-rose-800/70 bg-rose-50/70 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 text-[11px] font-bold flex items-center gap-1 hover:bg-rose-100 dark:hover:bg-rose-950/70 disabled:opacity-50 transition-colors"
      >
        <Trash2 className="w-3.5 h-3.5" />
        <span>清空</span>
      </button>

      <button
        type="submit"
        disabled={saving}
        className="px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-[11px] font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors"
      >
        <Save className="w-3.5 h-3.5" />
        <span>{saving ? "儲存中..." : "儲存設定"}</span>
      </button>
    </div>
  </div>
);
