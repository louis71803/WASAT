import React, { useCallback, useEffect, useState } from "react";
import { Download, Eraser, MoonStar, RefreshCw, Sparkles } from "lucide-react";
import type { PersonaResponse } from "@/api/agent";
import { consolidationApi, type ConsolidationStatusResponse } from "@/api/consolidation";
import { forgetMemoryApi } from "@/api/forgetMemory";
import { ForgetMemoryModal } from "@/components/memory/ForgetMemoryModal";
import { MemoryCleanupBox } from "@/components/memory/MemoryCleanupBox";

interface Props {
  activePersona?: PersonaResponse | null;
}

export const MemoryMaintenancePanel: React.FC<Props> = ({ activePersona = null }) => {
  const [status, setStatus] = useState<ConsolidationStatusResponse | null>(null);
  const [tombstoneCount, setTombstoneCount] = useState(0);
  const [running, setRunning] = useState(false);
  const [cleaning, setCleaning] = useState(false);
  const [showCleanupBox, setShowCleanupBox] = useState(false);
  const [cleanAutoDigests, setCleanAutoDigests] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [forgetOpen, setForgetOpen] = useState(false);

  const personaId = activePersona?.id ?? null;
  const personaName = activePersona?.name ?? "目前夥伴";

  const loadStatus = useCallback(async () => {
    const [st, tombs] = await Promise.all([
      consolidationApi.getStatus().catch(() => null),
      forgetMemoryApi.listTombstones().catch(() => ({ total: 0, items: [] })),
    ]);
    if (st) setStatus(st);
    setTombstoneCount(tombs.total);
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  const handleRunNow = async () => {
    setRunning(true);
    setNotice(null);
    try {
      const res = await consolidationApi.run(true);
      setNotice(
        res.status === "completed"
          ? `記憶整理完成：事實 +${res.facts_upserted}、人物 +${res.people_upserted}、策略 +${res.policies_upserted}`
          : `本次整理結果：${res.status}${res.reason ? ` (${res.reason})` : ""}`
      );
      await loadStatus();
    } catch (err: unknown) {
      setNotice(err instanceof Error ? err.message : "整理記憶失敗");
    } finally {
      setRunning(false);
    }
  };

  const handleToggleAutoDigest = async () => {
    if (!status) return;
    const next = !status.auto_digest_enabled;
    try {
      const updated = await consolidationApi.updateConfig({ auto_digest_enabled: next });
      setStatus(updated);
      setNotice(next ? "已開啟每日自動生成日誌摘要" : "已關閉每日自動生成日誌摘要");
    } catch (err: unknown) {
      setNotice(err instanceof Error ? err.message : "更新設定失敗");
    }
  };

  const handleCleanupNow = async () => {
    setCleaning(true);
    setNotice(null);
    try {
      const res = await consolidationApi.cleanup({
        remove_paused_auto_policies: true,
        remove_auto_digests: cleanAutoDigests,
        semantic_dedupe_with_llm: true,
        persona_id: personaId,
      });
      setNotice(
        `清理完成（${personaName}）：停用策略 -${res.paused_policies_deleted}、去重策略 -${res.policies_deduped}、過時事實 -${res.facts_superseded}` +
          (res.auto_digests_deleted > 0 ? `、舊自動日誌 -${res.auto_digests_deleted}` : "")
      );
      setShowCleanupBox(false);
      await loadStatus();
    } catch (err: unknown) {
      setNotice(err instanceof Error ? err.message : "清理重複記憶失敗");
    } finally {
      setCleaning(false);
    }
  };

  const handleExport = async () => {
    setExporting(true);
    setNotice(null);
    try {
      const data = await consolidationApi.exportMarkdown();
      const url = URL.createObjectURL(new Blob([data.markdown], { type: "text/markdown;charset=utf-8" }));
      const a = Object.assign(document.createElement("a"), { href: url, download: data.filename });
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      setNotice(`已匯出完整備份：${data.filename}`);
    } catch (err: unknown) {
      setNotice(err instanceof Error ? err.message : "匯出 Markdown 失敗");
    } finally {
      setExporting(false);
    }
  };

  const lastRunText = status?.last_run_at
    ? status.last_run_at.slice(5, 16).replace("T", " ")
    : "尚未執行";

  return (
    <div className="space-y-3 text-xs">
      <div className="flex items-center gap-2 font-extrabold text-[var(--wasat-text)]">
        <MoonStar className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
        <span>記憶自動整理與維護</span>
      </div>

      <div className="px-3.5 py-2.5 rounded-xl bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E6DCCE] dark:border-[#3A342E] text-[11px] text-[var(--wasat-text-muted)] font-mono leading-relaxed">
        上次整理 <strong className="text-[var(--wasat-text)]">{lastRunText}</strong>
        {" · "}
        待處理 <strong className="text-[var(--wasat-text)]">{status?.pending_messages ?? 0}</strong> 對話 /{" "}
        <strong className="text-[var(--wasat-text)]">{status?.pending_diaries ?? 0}</strong> 日記 /{" "}
        <strong className="text-[var(--wasat-text)]">{status?.pending_signals ?? 0}</strong> 訊號
        {" · "}
        <strong className="text-[var(--wasat-text)]">{tombstoneCount}</strong> 筆墓碑
        {" · "}
        冷卻 <strong className="text-[var(--wasat-text)]">{status?.cooldown_hours ?? 4}h</strong>
      </div>

      <label className="flex items-center justify-between gap-3 rounded-xl border border-[#E6DCCE] dark:border-[#3A342E] bg-[#FAF6F0]/75 dark:bg-[#211E1B] px-3.5 py-2.5 cursor-pointer hover:border-[#D97757]/45 transition-colors select-none">
        <span className="text-xs font-bold text-[var(--wasat-text)]">每日自動生成日誌摘要</span>
        <input
          type="checkbox"
          checked={Boolean(status?.auto_digest_enabled)}
          onChange={() => void handleToggleAutoDigest()}
          className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer shrink-0"
        />
      </label>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          disabled={running || status?.running}
          onClick={() => void handleRunNow()}
          className="px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-[11px] flex items-center gap-1.5 disabled:opacity-50 transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${running ? "animate-spin" : ""}`} />
          <span>{running ? "整理中..." : "立即整理記憶"}</span>
        </button>

        <button
          type="button"
          disabled={cleaning}
          onClick={() => setShowCleanupBox((v) => !v)}
          className="px-3 py-1.5 rounded-xl bg-[#FFFDF9] dark:bg-[#26221F] border border-[#DFD4C4] dark:border-[#3A342E] text-[var(--wasat-text)] font-bold text-[11px] flex items-center gap-1.5 hover:bg-[#F5EFE6] dark:hover:bg-[#2E2925] transition-colors"
        >
          <Sparkles className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
          <span>整理重複</span>
        </button>

        <button
          type="button"
          disabled={exporting}
          onClick={() => void handleExport()}
          className="px-3 py-1.5 rounded-xl bg-[#FFFDF9] dark:bg-[#26221F] border border-[#DFD4C4] dark:border-[#3A342E] text-[var(--wasat-text)] font-bold text-[11px] flex items-center gap-1.5 hover:bg-[#F5EFE6] dark:hover:bg-[#2E2925] transition-colors"
        >
          <Download className="w-3.5 h-3.5 text-[var(--wasat-text-muted)]" />
          <span>{exporting ? "匯出中..." : "匯出備份"}</span>
        </button>

        <button
          type="button"
          onClick={() => setForgetOpen(true)}
          className="px-3 py-1.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800/70 text-rose-700 dark:text-rose-300 font-bold text-[11px] flex items-center gap-1.5 hover:bg-rose-100 dark:hover:bg-rose-950/70 transition-colors"
        >
          <Eraser className="w-3.5 h-3.5" />
          <span>安全遺忘</span>
        </button>
      </div>

      {showCleanupBox && (
        <MemoryCleanupBox
          personaName={personaName}
          cleanAutoDigests={cleanAutoDigests}
          cleaning={cleaning}
          onChangeCleanAutoDigests={setCleanAutoDigests}
          onCancel={() => setShowCleanupBox(false)}
          onConfirm={() => void handleCleanupNow()}
        />
      )}

      {notice && (
        <div className="text-[11px] px-3 py-2 rounded-xl bg-[var(--wasat-accent-soft)]/70 border border-[#D97757]/25 text-[#A84F33] dark:text-[#F0AD93]">
          {notice}
        </div>
      )}

      <ForgetMemoryModal isOpen={forgetOpen} onClose={() => setForgetOpen(false)} onCompleted={loadStatus} />
    </div>
  );
};
