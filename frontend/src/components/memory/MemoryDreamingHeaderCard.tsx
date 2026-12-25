import React from "react";
import { Download, MoonStar, RefreshCw, Sparkles } from "lucide-react";
import type { ConsolidationStatusResponse } from "@/api/consolidation";
import { MemoryCleanupBox } from "./MemoryCleanupBox";

interface Props {
  status: ConsolidationStatusResponse | null;
  activePersonaName: string;
  running: boolean;
  cleaning: boolean;
  exporting: boolean;
  showCleanupBox: boolean;
  cleanAutoDigests: boolean;
  notice: string | null;
  onRunNow: () => void;
  onToggleAutoDigest: () => void;
  onToggleCleanupBox: () => void;
  onChangeCleanAutoDigests: (checked: boolean) => void;
  onConfirmCleanup: () => void;
  onExport: () => void;
}

export const MemoryDreamingHeaderCard: React.FC<Props> = ({
  status,
  activePersonaName,
  running,
  cleaning,
  exporting,
  showCleanupBox,
  cleanAutoDigests,
  notice,
  onRunNow,
  onToggleAutoDigest,
  onToggleCleanupBox,
  onChangeCleanAutoDigests,
  onConfirmCleanup,
  onExport,
}) => {
  return (
    <div className="p-3 rounded-xl bg-[var(--wasat-accent-soft)]/70 border border-[#D97757]/25 dark:border-[#E88D6D]/25 space-y-2.5">
      <div className="flex items-center justify-between">
        <span className="font-bold text-[#A84F33] dark:text-[#F0AD93] flex items-center gap-1.5 text-[11px]">
          <MoonStar className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
          L4 記憶做夢中心
        </span>
        <span className="text-[10px] text-[var(--wasat-text-muted)]">
          冷卻 {status?.cooldown_hours ?? 4}h
        </span>
      </div>

      <div className="grid grid-cols-2 gap-1.5 text-[10px]">
        <div className="p-1.5 rounded-lg bg-[var(--wasat-surface)]/90 border border-[var(--wasat-border)]">
          <div className="text-[var(--wasat-text-muted)]">待處理對話 / 日記 / 訊號</div>
          <div className="font-bold text-[var(--wasat-text)]">
            {status?.pending_messages ?? 0} 則 / {status?.pending_diaries ?? 0} 篇 / {status?.pending_signals ?? 0} 個
          </div>
        </div>
        <div className="p-1.5 rounded-lg bg-[var(--wasat-surface)]/90 border border-[var(--wasat-border)]">
          <div className="text-[var(--wasat-text-muted)]">上次做夢時間</div>
          <div className="font-bold text-[var(--wasat-text)] truncate">
            {status?.last_run_at ? status.last_run_at.slice(0, 16).replace("T", " ") : "尚未執行"}
          </div>
        </div>
      </div>

      <label className="flex items-center gap-1.5 text-[10px] text-[var(--wasat-text-muted)] cursor-pointer select-none">
        <input
          type="checkbox"
          checked={Boolean(status?.auto_digest_enabled)}
          onChange={onToggleAutoDigest}
          className="w-3.5 h-3.5 rounded accent-[#D97757] cursor-pointer"
        />
        <span>每日自動生成日誌摘要（預設關閉，手寫日記永遠自動參與做夢萃取）</span>
      </label>

      <div className="flex gap-1.5">
        <button
          type="button"
          disabled={running || status?.running}
          onClick={onRunNow}
          className="flex-1 py-1.5 px-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-[11px] flex items-center justify-center gap-1 disabled:opacity-50"
        >
          <RefreshCw className={`w-3 h-3 ${running ? "animate-spin" : ""}`} />
          <span>{running ? "整理中..." : "🌙 立即整理記憶"}</span>
        </button>
        <button
          type="button"
          disabled={cleaning}
          onClick={onToggleCleanupBox}
          className="py-1.5 px-2 rounded-xl bg-[var(--wasat-surface)] border border-[#D97757]/35 text-[#B8593B] dark:text-[#F0AD93] font-bold text-[11px] flex items-center gap-1 hover:bg-[var(--wasat-accent-soft)] whitespace-nowrap"
          title={`安全清理「${activePersonaName}」的重複與停用策略（絕不動手動鎖定項目）`}
        >
          <Sparkles className="w-3 h-3" />
          <span>🧹 整理重複</span>
        </button>
        <button
          type="button"
          disabled={exporting}
          onClick={onExport}
          className="py-1.5 px-2 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[var(--wasat-text)] font-bold text-[11px] flex items-center gap-1 hover:bg-[var(--wasat-surface-muted)]"
          title="匯出完整記憶備份（含所有夥伴設定與專屬策略）"
        >
          <Download className="w-3 h-3" />
        </button>
      </div>

      {showCleanupBox && (
        <MemoryCleanupBox
          personaName={activePersonaName}
          cleanAutoDigests={cleanAutoDigests}
          cleaning={cleaning}
          onChangeCleanAutoDigests={onChangeCleanAutoDigests}
          onCancel={onToggleCleanupBox}
          onConfirm={onConfirmCleanup}
        />
      )}

      {notice && (
        <div className="text-[10px] px-2 py-1 rounded-lg bg-[var(--wasat-surface)]/90 text-[#A84F33] dark:text-[#F0AD93]">
          {notice}
        </div>
      )}
    </div>
  );
};
