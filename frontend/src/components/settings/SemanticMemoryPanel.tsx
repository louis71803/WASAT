import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Brain, CheckCircle2, ChevronDown, ChevronRight, XCircle } from "lucide-react";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import type { RoleAssignmentState } from "@/api/modelRoles";
import { semanticMemoryApi, type SemanticMemoryStatusResponse } from "@/api/semanticMemory";
import { SemanticMemoryActionsBar } from "./SemanticMemoryActionsBar";

interface Props {
  embeddingRole?: RoleAssignmentState | null;
  decisionConfigured?: boolean;
  refreshKey: number;
  embedded?: boolean;
}

export const SemanticMemoryPanel: React.FC<Props> = ({
  decisionConfigured = false,
  refreshKey,
  embedded = false,
}) => {
  const [status, setStatus] = useState<SemanticMemoryStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [enabled, setEnabled] = useState(false);
  const [autoRecallEnabled, setAutoRecallEnabled] = useState(false);
  const [autoRecallTopK, setAutoRecallTopK] = useState(3);
  const [autoRecallMinScore, setAutoRecallMinScore] = useState(0.55);
  const [feedback, setFeedback] = useState<{ text: string; isErr: boolean } | null>(null);

  const syncFromStatus = (res: SemanticMemoryStatusResponse) => {
    setStatus(res);
    setEnabled(res.enabled);
    setAutoRecallEnabled(res.auto_recall_enabled);
    setAutoRecallTopK(res.auto_recall_top_k);
    setAutoRecallMinScore(res.auto_recall_min_score);
  };

  const loadStatus = useCallback(async () => {
    try {
      syncFromStatus(await semanticMemoryApi.getStatus());
    } catch (err) {
      setFeedback({ text: `讀取語意記憶設定失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus, refreshKey]);

  const handleToggleEnabled = async (nextVal: boolean) => {
    const turningOn = nextVal && !enabled;
    setEnabled(nextVal);
    if (turningOn) setAutoRecallEnabled(true);
    setSaving(true);
    setFeedback(null);
    try {
      syncFromStatus(
        await semanticMemoryApi.updateConfig(
          turningOn ? { enabled: nextVal, auto_recall_enabled: true } : { enabled: nextVal }
        )
      );
    } catch (err) {
      setFeedback({ text: `切換開關失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      const updated = await semanticMemoryApi.updateConfig({
        enabled,
        auto_recall_enabled: autoRecallEnabled,
        auto_recall_top_k: autoRecallTopK,
        auto_recall_min_score: autoRecallMinScore,
      });
      syncFromStatus(updated);
      setFeedback({ text: "語意記憶設定已儲存！", isErr: false });
    } catch (err) {
      setFeedback({ text: `儲存失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setSaving(false);
    }
  };

  const handleReindex = async (fullRebuild: boolean) => {
    if (fullRebuild && !window.confirm("確定要清空並重建全部對話與日記向量索引嗎？")) return;
    setReindexing(true);
    setFeedback(null);
    try {
      const res = await semanticMemoryApi.reindex(fullRebuild);
      await loadStatus();
      setFeedback(
        res.errors.length > 0
          ? { text: `索引部分失敗：已建對話 ${res.indexed_messages} / 日記 ${res.indexed_diaries} 筆（${res.errors[0]}）`, isErr: true }
          : { text: `${fullRebuild ? "重建" : "補建"}完成！新增對話 ${res.indexed_messages} 筆、日記 ${res.indexed_diaries} 筆（略過 ${res.skipped} 筆）。`, isErr: false }
      );
    } catch (err) {
      setFeedback({ text: `索引作業失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setReindexing(false);
    }
  };

  const handleClear = async () => {
    if (!window.confirm("確定要清空所有語意向量索引嗎？（原始對話與日記不會受影響）")) return;
    setClearing(true);
    setFeedback(null);
    try {
      const res = await semanticMemoryApi.clearIndex();
      await loadStatus();
      setFeedback({ text: `已清空 ${res.deleted} 筆語意向量索引。`, isErr: false });
    } catch (err) {
      setFeedback({ text: `清空失敗：${err instanceof Error ? err.message : String(err)}`, isErr: true });
    } finally {
      setClearing(false);
    }
  };

  if (loading) {
    const body = <div className="text-xs text-[var(--wasat-text-muted)] py-2">載入長期語意記憶設定中...</div>;
    return embedded ? body : <WarmInteractiveCard glowTone="neutral" padding="md">{body}</WarmInteractiveCard>;
  }

  const rowCls =
    "flex items-center justify-between gap-3 rounded-xl border border-[#E6DCCE] dark:border-[#3A342E] bg-[#FAF6F0]/75 dark:bg-[#211E1B] px-3.5 py-2.5 cursor-pointer hover:border-[#D97757]/45 transition-colors select-none";
  const inputCls =
    "w-full px-3 py-1.5 text-xs font-mono rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#191614] text-[var(--wasat-text)]";

  const content = (
    <form onSubmit={(e) => void handleSave(e)} className="space-y-3 text-xs">
      {!embedded && (
        <h2 className="text-sm font-extrabold flex items-center gap-2 text-[var(--wasat-text)]">
          <Brain className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
          <span>長期語意記憶</span>
        </h2>
      )}

      {status && status.mismatched_count > 0 && (
        <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-[11px] flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>偵測到 {status.mismatched_count} 筆索引與目前模型「{status.embedding_model || "未設定"}」不符，建議點擊「重建」對齊維度。</span>
        </div>
      )}

      {status?.last_error && (
        <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300 text-[11px] font-mono flex items-center gap-2">
          <XCircle className="w-4 h-4 shrink-0" />
          <span>最近索引錯誤：{status.last_error}</span>
        </div>
      )}

      <div className="space-y-1.5">
        <label className={rowCls}>
          <span className="font-bold text-[var(--wasat-text)]">啟用長期語意記憶</span>
          <input type="checkbox" checked={enabled} disabled={saving} onChange={(e) => void handleToggleEnabled(e.target.checked)} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer shrink-0" />
        </label>

        <label className={rowCls}>
          <span className="flex items-center gap-2 min-w-0">
            <span className="font-bold text-[var(--wasat-text)] truncate">對話時自動聯想過去記憶</span>
            {decisionConfigured && (
              <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-[#EFEAE0] dark:bg-[#2E2925] text-[var(--wasat-text-muted)] shrink-0">智慧分流把關</span>
            )}
          </span>
          <input type="checkbox" checked={autoRecallEnabled} onChange={(e) => setAutoRecallEnabled(e.target.checked)} className="w-4 h-4 rounded accent-[#D97757] dark:accent-[#E88D6D] cursor-pointer shrink-0" />
        </label>
      </div>

      <div className="rounded-xl border border-[#E6DCCE] dark:border-[#3A342E] bg-[#FAF6F0]/50 dark:bg-[#211E1B]/70 overflow-hidden">
        <button type="button" onClick={() => setShowAdvanced((v) => !v)} className="w-full px-3.5 py-2 flex items-center gap-1.5 text-[11px] font-bold text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] transition-colors">
          {showAdvanced ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
          <span>進階搜尋參數（參考 {autoRecallTopK} 筆 · 門檻 {autoRecallMinScore.toFixed(2)}）</span>
        </button>

        {showAdvanced && (
          <div className="px-3.5 pb-3 pt-2 border-t border-dashed border-[#E6DCCE] dark:border-[#3A342E] grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">每次參考記憶筆數（1 – 5）</label>
              <input type="number" min={1} max={5} value={autoRecallTopK} onChange={(e) => { const n = Number(e.target.value); if (!Number.isNaN(n)) setAutoRecallTopK(Math.max(1, Math.min(5, n))); }} className={inputCls} />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[var(--wasat-text-muted)] mb-1">相關程度門檻（0.30 – 0.90）</label>
              <input type="number" min={0.3} max={0.9} step={0.05} value={autoRecallMinScore} onChange={(e) => { const n = Number(e.target.value); if (!Number.isNaN(n)) setAutoRecallMinScore(Math.max(0.3, Math.min(0.9, n))); }} className={inputCls} />
            </div>
          </div>
        )}
      </div>

      {feedback && (
        <div className={`px-3 py-2 rounded-xl text-[11px] font-semibold flex items-center gap-2 border ${feedback.isErr ? "bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-300 border-rose-200 dark:border-rose-800" : "bg-[#4F8A6E]/[0.12] text-[#3D6E56] dark:text-[#86C4A4] border-[#4F8A6E]/30"}`}>
          {feedback.isErr ? <XCircle className="w-3.5 h-3.5 shrink-0" /> : <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />}
          <span>{feedback.text}</span>
        </div>
      )}

      <SemanticMemoryActionsBar
        indexedMessages={status?.indexed_messages ?? 0}
        indexedDiaries={status?.indexed_diaries ?? 0}
        sqliteVecAvailable={Boolean(status?.sqlite_vec_available)}
        saving={saving}
        reindexing={reindexing}
        clearing={clearing}
        onReindex={(rebuild) => void handleReindex(rebuild)}
        onClear={() => void handleClear()}
      />
    </form>
  );

  return embedded ? content : <WarmInteractiveCard glowTone="sage" padding="md">{content}</WarmInteractiveCard>;
};
