import React, { useCallback, useEffect, useState } from "react";
import { BookOpen, Eraser, ShieldCheck } from "lucide-react";
import type { PersonaResponse } from "@/api/agent";
import {
  consolidationApi,
  type ConsolidationStatusResponse,
  type MemoryBriefItem,
  type PersonEntityItem,
  type RelationshipPolicyItem,
} from "@/api/consolidation";
import { forgetMemoryApi } from "@/api/forgetMemory";
import { ForgetMemoryModal } from "./ForgetMemoryModal";
import { MemoryDreamingHeaderCard } from "./MemoryDreamingHeaderCard";
import { MemoryEntitiesSection } from "./MemoryEntitiesSection";

interface Props {
  activePersona: PersonaResponse | null;
  onMemoryChanged: () => Promise<void>;
}

export const MemoryDreamingPanel: React.FC<Props> = ({ activePersona, onMemoryChanged }) => {
  const [status, setStatus] = useState<ConsolidationStatusResponse | null>(null);
  const [latestBrief, setLatestBrief] = useState<MemoryBriefItem | null>(null);
  const [people, setPeople] = useState<PersonEntityItem[]>([]);
  const [policies, setPolicies] = useState<RelationshipPolicyItem[]>([]);
  const [tombstoneCount, setTombstoneCount] = useState(0);
  const [running, setRunning] = useState(false);
  const [cleaning, setCleaning] = useState(false);
  const [showCleanupBox, setShowCleanupBox] = useState(false);
  const [cleanAutoDigests, setCleanAutoDigests] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [forgetOpen, setForgetOpen] = useState(false);

  const activePersonaId = activePersona?.id ?? null;
  const activePersonaName = activePersona?.name ?? "目前夥伴";

  const loadAll = useCallback(async () => {
    const [st, ov, ppl, pols, tombs] = await Promise.all([
      consolidationApi.getStatus(),
      consolidationApi.getOverview(activePersonaId),
      consolidationApi.listPeople(),
      consolidationApi.listPolicies(activePersonaId),
      forgetMemoryApi.listTombstones(),
    ]);
    setStatus(st);
    setLatestBrief(ov.latest_brief);
    setPeople(ppl);
    setPolicies(pols);
    setTombstoneCount(tombs.total);
  }, [activePersonaId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleRunNow = async () => {
    setRunning(true);
    setNotice(null);
    try {
      const res = await consolidationApi.run(true);
      setNotice(
        res.status === "completed"
          ? `做夢整理完成：事實 +${res.facts_upserted}、人物 +${res.people_upserted}、策略 +${res.policies_upserted}`
          : `本次整理結果：${res.status}${res.reason ? ` (${res.reason})` : ""}`
      );
      await loadAll();
      await onMemoryChanged();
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
      setNotice(next ? "已開啟每日自動日誌摘要（選配）" : "已關閉每日自動日誌（僅保留手寫日記與做夢萃取）");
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
        persona_id: activePersonaId,
      });
      setNotice(
        `清理完成（${activePersonaName}）：停用策略 -${res.paused_policies_deleted}、語意去重策略 -${res.policies_deduped}、過時事實 -${res.facts_superseded}` +
          (res.auto_digests_deleted > 0 ? `、舊自動日誌 -${res.auto_digests_deleted}` : "")
      );
      setShowCleanupBox(false);
      await loadAll();
      await onMemoryChanged();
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
      const blob = new Blob([data.markdown], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = data.filename;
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

  const handleSyncAll = async () => {
    await loadAll();
    await onMemoryChanged();
  };

  return (
    <>
      <div className="space-y-3 overflow-y-auto max-h-[calc(100vh-12rem)] pr-1 text-xs">
        <MemoryDreamingHeaderCard
          status={status}
          activePersonaName={activePersonaName}
          running={running}
          cleaning={cleaning}
          exporting={exporting}
          showCleanupBox={showCleanupBox}
          cleanAutoDigests={cleanAutoDigests}
          notice={notice}
          onRunNow={() => void handleRunNow()}
          onToggleAutoDigest={() => void handleToggleAutoDigest()}
          onToggleCleanupBox={() => setShowCleanupBox((v) => !v)}
          onChangeCleanAutoDigests={setCleanAutoDigests}
          onConfirmCleanup={() => void handleCleanupNow()}
          onExport={() => void handleExport()}
        />

        <div className="p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/60 border border-[var(--wasat-border)] space-y-1.5">
          <div className="flex items-center justify-between gap-1">
            <span className="text-[11px] font-bold text-[var(--wasat-text)] flex items-center gap-1">
              <BookOpen className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
              近期生活脈絡簡報
              <span className="text-[9px] font-semibold px-1.5 py-0.5 rounded-full bg-[#4F8A6E]/12 text-[#4F8A6E] dark:text-[#6EB08F]">
                全夥伴共用
              </span>
            </span>
            {latestBrief && (
              <span className="text-[9px] text-[var(--wasat-text-muted)]">
                {latestBrief.created_at.slice(0, 10)}
              </span>
            )}
          </div>
          {latestBrief ? (
            <p className="text-[11px] text-[var(--wasat-text-muted)] whitespace-pre-wrap leading-relaxed">
              {latestBrief.brief_md}
            </p>
          ) : (
            <p className="text-[10px] text-[var(--wasat-text-muted)] py-1">
              尚未產生近況簡報，累積對話或手寫日記後可點擊立即整理。
            </p>
          )}
        </div>

        <MemoryEntitiesSection
          activePersona={activePersona}
          people={people}
          policies={policies}
          onChanged={handleSyncAll}
        />

        <div className="p-2.5 rounded-xl bg-rose-50/70 dark:bg-rose-950/30 border border-rose-200/70 dark:border-rose-900/60 space-y-2">
          <div className="flex items-center justify-between text-[10px] text-rose-700 dark:text-rose-300">
            <span className="font-semibold flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5" />
              生效中防寫回墓碑（全夥伴共用）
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

      <ForgetMemoryModal isOpen={forgetOpen} onClose={() => setForgetOpen(false)} onCompleted={handleSyncAll} />
    </>
  );
};
