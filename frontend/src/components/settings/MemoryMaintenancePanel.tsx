import React, { useCallback, useEffect, useState } from "react";
import { Download, Eraser, MoonStar, RefreshCw, ShieldCheck, Sparkles } from "lucide-react";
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
      setNotice(next ? "已開啟每日自動生成日誌摘要" : "已關閉每日自動日誌（手寫日記仍會自動參與整理）");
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
      setNotice(`清理完成（${personaName}）：停用策略 -${res.paused_policies_deleted}、去重策略 -${res.policies_deduped}、過時事實 -${res.facts_superseded}` + (res.auto_digests_deleted > 0 ? `、舊自動日誌 -${res.auto_digests_deleted}` : ""));
      setShowCleanupBox(false);
      await loadStatus();
    } catch (err: unknown) {
      setNotice(err instanceof Error ? err.message : "清理重複記憶失敗");
    } finally { setCleaning(false); }
  };

  const handleExport = async () => {
    setExporting(true); setNotice(null);
    try {
      const data = await consolidationApi.exportMarkdown();
      const url = URL.createObjectURL(new Blob([data.markdown], { type: "text/markdown;charset=utf-8" }));
      const a = Object.assign(document.createElement("a"), { href: url, download: data.filename });
      document.body.appendChild(a); a.click(); document.body.removeChild(a); URL.revokeObjectURL(url);
      setNotice(`已匯出完整備份：${data.filename}`);
    } catch (err: unknown) {
      setNotice(err instanceof Error ? err.message : "匯出 Markdown 失敗");
    } finally { setExporting(false); }
  };

  return (
    <div className="space-y-3 text-xs">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-extrabold text-[var(--wasat-text)]">
          <MoonStar className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
          <span>記憶自動整理與維護</span>
        </div>
        <span className="text-[11px] text-[var(--wasat-text-muted)]">
          冷卻間隔 {status?.cooldown_hours ?? 4} 小時
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <div className="p-2.5 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)]">
          <div className="text-[10px] text-[var(--wasat-text-muted)]">上次整理時間</div>
          <div className="font-bold text-[var(--wasat-text)] mt-0.5">
            {status?.last_run_at ? status.last_run_at.slice(0, 16).replace("T", " ") : "尚未執行"}
          </div>
        </div>
        <div className="p-2.5 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)]">
          <div className="text-[10px] text-[var(--wasat-text-muted)]">待處理對話 / 日記 / 訊號</div>
          <div className="font-bold text-[var(--wasat-text)] mt-0.5">
            {status?.pending_messages ?? 0} 則 / {status?.pending_diaries ?? 0} 篇 / {status?.pending_signals ?? 0} 個
          </div>
        </div>
        <div className="p-2.5 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)]">
          <div className="text-[10px] text-[var(--wasat-text-muted)] flex items-center gap-1">
            <ShieldCheck className="w-3 h-3 text-rose-500" />
            <span>防寫回遺忘墓碑（全夥伴共用）</span>
          </div>
          <div className="font-bold text-[var(--wasat-text)] mt-0.5">{tombstoneCount} 筆生效中</div>
        </div>
      </div>

      <label className="flex items-center gap-2 text-[11px] text-[var(--wasat-text-muted)] cursor-pointer select-none">
        <input
          type="checkbox"
          checked={Boolean(status?.auto_digest_enabled)}
          onChange={() => void handleToggleAutoDigest()}
          className="w-3.5 h-3.5 rounded accent-[#D97757] cursor-pointer"
        />
        <span>每日自動生成日誌摘要（預設關閉；手寫日記永遠會自動參與記憶整理）</span>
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
          className="px-3 py-1.5 rounded-xl bg-[var(--wasat-surface)] border border-[#D97757]/35 text-[#B8593B] dark:text-[#F0AD93] font-bold text-[11px] flex items-center gap-1.5 hover:bg-[var(--wasat-accent-soft)] transition-colors"
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>整理重複記憶</span>
        </button>

        <button
          type="button"
          disabled={exporting}
          onClick={() => void handleExport()}
          className="px-3 py-1.5 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[var(--wasat-text)] font-bold text-[11px] flex items-center gap-1.5 hover:bg-[var(--wasat-surface-muted)] transition-colors"
        >
          <Download className="w-3.5 h-3.5" />
          <span>{exporting ? "匯出中..." : "匯出 Markdown 備份"}</span>
        </button>

        <button
          type="button"
          onClick={() => setForgetOpen(true)}
          className="px-3 py-1.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800/70 text-rose-700 dark:text-rose-300 font-bold text-[11px] flex items-center gap-1.5 hover:bg-rose-100 dark:hover:bg-rose-950/70 transition-colors"
        >
          <Eraser className="w-3.5 h-3.5" />
          <span>🧹 安全遺忘話題</span>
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
