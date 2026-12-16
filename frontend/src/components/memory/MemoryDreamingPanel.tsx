import React, { useCallback, useEffect, useState } from "react";
import { BookOpen, Download, Eraser, MoonStar, RefreshCw, ShieldCheck } from "lucide-react";
import {
  consolidationApi,
  type ConsolidationStatusResponse,
  type MemoryBriefItem,
  type PersonEntityItem,
  type RelationshipPolicyItem,
} from "@/api/consolidation";
import { forgetMemoryApi } from "@/api/forgetMemory";
import { ForgetMemoryModal } from "./ForgetMemoryModal";
import { MemoryEntitiesSection } from "./MemoryEntitiesSection";

interface Props {
  onMemoryChanged: () => Promise<void>;
}

export const MemoryDreamingPanel: React.FC<Props> = ({ onMemoryChanged }) => {
  const [status, setStatus] = useState<ConsolidationStatusResponse | null>(null);
  const [latestBrief, setLatestBrief] = useState<MemoryBriefItem | null>(null);
  const [people, setPeople] = useState<PersonEntityItem[]>([]);
  const [policies, setPolicies] = useState<RelationshipPolicyItem[]>([]);
  const [tombstoneCount, setTombstoneCount] = useState(0);
  const [running, setRunning] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [forgetOpen, setForgetOpen] = useState(false);

  const loadAll = useCallback(async () => {
    const [st, ov, ppl, pols, tombs] = await Promise.all([
      consolidationApi.getStatus(),
      consolidationApi.getOverview(),
      consolidationApi.listPeople(),
      consolidationApi.listPolicies(),
      forgetMemoryApi.listTombstones(),
    ]);
    setStatus(st);
    setLatestBrief(ov.latest_brief);
    setPeople(ppl);
    setPolicies(pols);
    setTombstoneCount(tombs.total);
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleRunNow = async () => {
    setRunning(true);
    setNotice(null);
    try {
      const res = await consolidationApi.run(true);
      if (res.status === "completed") {
        setNotice(
          `做夢整理完成：事實 +${res.facts_upserted}、人物 +${res.people_upserted}、策略 +${res.policies_upserted}`
        );
      } else {
        setNotice(`本次整理結果：${res.status}${res.reason ? ` (${res.reason})` : ""}`);
      }
      await loadAll();
      await onMemoryChanged();
    } catch (err: unknown) {
      setNotice(err instanceof Error ? err.message : "整理記憶失敗");
    } finally {
      setRunning(false);
    }
  };

  const handleExport = async () => {
    setExporting(true);
    setNotice(null);
    try {
      const data = await consolidationApi.exportMarkdown();
      const blob = new Blob([data.markdown], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = data.filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      setNotice(`已匯出備份：${data.filename}`);
    } catch (err: unknown) {
      setNotice(err instanceof Error ? err.message : "匯出 Markdown 失敗");
    } finally {
      setExporting(false);
    }
  };

  const handleSyncAll = async () => {
    await loadAll();
    await onMemoryChanged();
  };

  return (
    <>
      <div className="space-y-3 overflow-y-auto max-h-[calc(100vh-12rem)] pr-1 text-xs">
        {/* Status & Controls Card */}
        <div className="p-3 rounded-xl bg-gradient-to-br from-indigo-50/90 to-violet-50/70 dark:from-indigo-950/40 dark:to-violet-950/30 border border-indigo-200/70 dark:border-indigo-800/60 space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="font-bold text-indigo-800 dark:text-indigo-200 flex items-center gap-1.5 text-[11px]">
              <MoonStar className="w-3.5 h-3.5" />
              L4 記憶做夢中心
            </span>
            <span className="text-[10px] text-slate-500 dark:text-slate-400">
              冷卻 {status?.cooldown_hours ?? 4}h
            </span>
          </div>

          <div className="grid grid-cols-2 gap-1.5 text-[10px]">
            <div className="p-1.5 rounded-lg bg-white/80 dark:bg-slate-900/60 border border-indigo-100 dark:border-slate-800">
              <div className="text-slate-400">待處理對話 / 訊號</div>
              <div className="font-bold text-slate-800 dark:text-slate-100">
                {status?.pending_messages ?? 0} 則 / {status?.pending_signals ?? 0} 個
              </div>
            </div>
            <div className="p-1.5 rounded-lg bg-white/80 dark:bg-slate-900/60 border border-indigo-100 dark:border-slate-800">
              <div className="text-slate-400">上次做夢時間</div>
              <div className="font-bold text-slate-800 dark:text-slate-100 truncate">
                {status?.last_run_at ? status.last_run_at.slice(0, 16).replace("T", " ") : "尚未執行"}
              </div>
            </div>
          </div>

          <div className="flex gap-1.5">
            <button
              type="button"
              disabled={running || status?.running}
              onClick={handleRunNow}
              className="flex-1 py-1.5 px-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-[11px] flex items-center justify-center gap-1 disabled:opacity-50"
            >
              <RefreshCw className={`w-3 h-3 ${running ? "animate-spin" : ""}`} />
              <span>{running ? "整理中..." : "🌙 立即整理記憶"}</span>
            </button>
            <button
              type="button"
              disabled={exporting}
              onClick={handleExport}
              className="py-1.5 px-2.5 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold text-[11px] flex items-center gap-1 hover:bg-slate-50 dark:hover:bg-slate-700"
              title="匯出 Markdown 記憶備份"
            >
              <Download className="w-3 h-3" />
              <span>匯出</span>
            </button>
          </div>

          {notice && (
            <div className="text-[10px] px-2 py-1 rounded-lg bg-white/80 dark:bg-slate-900/70 text-indigo-700 dark:text-indigo-300">
              {notice}
            </div>
          )}
        </div>

        {/* Layer-3 Recent Life Brief */}
        <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/70 space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-slate-700 dark:text-slate-200 flex items-center gap-1">
              <BookOpen className="w-3.5 h-3.5 text-emerald-500" />
              近期生活脈絡簡報
            </span>
            {latestBrief && (
              <span className="text-[9px] text-slate-400">{latestBrief.created_at.slice(0, 10)}</span>
            )}
          </div>
          {latestBrief ? (
            <p className="text-[11px] text-slate-600 dark:text-slate-300 whitespace-pre-wrap leading-relaxed">
              {latestBrief.brief_md}
            </p>
          ) : (
            <p className="text-[10px] text-slate-400 py-1">尚未產生近況簡報，累積對話後可點擊立即整理。</p>
          )}
        </div>

        {/* Layer-5 Policies & Layer-4 People */}
        <MemoryEntitiesSection people={people} policies={policies} onChanged={handleSyncAll} />

        {/* Safe Forget Footer */}
        <div className="p-2.5 rounded-xl bg-rose-50/70 dark:bg-rose-950/30 border border-rose-200/70 dark:border-rose-900/60 space-y-2">
          <div className="flex items-center justify-between text-[10px] text-rose-700 dark:text-rose-300">
            <span className="font-semibold flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5" />
              生效中防寫回墓碑
            </span>
            <span className="font-bold">{tombstoneCount} 筆</span>
          </div>
          <button
            type="button"
            onClick={() => setForgetOpen(true)}
            className="w-full py-1.5 px-2.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white font-bold text-[11px] flex items-center justify-center gap-1.5"
          >
            <Eraser className="w-3.5 h-3.5" />
            <span>🧹 安全遺忘話題</span>
          </button>
        </div>
      </div>

      <ForgetMemoryModal
        isOpen={forgetOpen}
        onClose={() => setForgetOpen(false)}
        onCompleted={handleSyncAll}
      />
    </>
  );
};
