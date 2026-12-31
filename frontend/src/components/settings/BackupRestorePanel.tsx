import React, { useRef, useState } from "react";
import { AlertTriangle, Archive, Camera, CheckCircle2, Download, History, RefreshCw, RotateCcw, Upload } from "lucide-react";
import { backupApi, type BackupStatusResponse, type RestoreResponse, type SnapshotInfo } from "@/api/backup";
import { BackupRestoreConfirmModal } from "@/components/settings/BackupRestoreConfirmModal";
import { SettingsAccordionItem } from "@/components/settings/SettingsAccordionItem";

interface Props {
  status: BackupStatusResponse | null;
  onStatusChange: (next: BackupStatusResponse) => void;
}

type PendingRestoreTarget =
  | { kind: "file"; file: File; label: string }
  | { kind: "snapshot"; snapshot: SnapshotInfo; label: string };

export function formatBackupBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatSnapshotTime(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString("zh-TW", { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false });
}

export const BackupRestorePanel: React.FC<Props> = ({ status, onStatusChange }) => {
  const [includeSecrets, setIncludeSecrets] = useState(true);
  const [includeAttachments, setIncludeAttachments] = useState(false);
  const [busyAction, setBusyAction] = useState<"export" | "snapshot" | "restore" | null>(null);
  const [pendingRestore, setPendingRestore] = useState<PendingRestoreTarget | null>(null);
  const [feedback, setFeedback] = useState<{ tone: "success" | "warning" | "error"; text: string; suggestReload?: boolean } | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const refreshStatus = async () => {
    const next = await backupApi.getStatus().catch(() => null);
    if (next) onStatusChange(next);
  };

  const handleExport = async () => {
    setBusyAction("export");
    setFeedback(null);
    try {
      const filename = await backupApi.exportZip({ includeSecrets, includeAttachments });
      setFeedback({ tone: "success", text: `已下載完整備份：${filename}` });
    } catch (err) {
      setFeedback({ tone: "error", text: err instanceof Error ? err.message : "匯出失敗" });
    } finally {
      setBusyAction(null);
    }
  };

  const handleSnapshot = async () => {
    setBusyAction("snapshot");
    setFeedback(null);
    try {
      const snap = await backupApi.createSnapshot();
      await refreshStatus();
      setFeedback({ tone: "success", text: `已建立本機快照：${snap.filename}` });
    } catch (err) {
      setFeedback({ tone: "error", text: err instanceof Error ? err.message : "建立快照失敗" });
    } finally {
      setBusyAction(null);
    }
  };

  const handleRestoreResult = (res: RestoreResponse) => {
    setFeedback({ tone: res.secrets_decryptable ? "success" : "warning", text: res.warning || res.message, suggestReload: true });
  };

  const handleConfirmRestore = async () => {
    if (!pendingRestore) return;
    const target = pendingRestore;
    setPendingRestore(null);
    setBusyAction("restore");
    setFeedback(null);
    try {
      const res =
        target.kind === "file"
          ? await backupApi.restoreFile(target.file)
          : await backupApi.restoreSnapshot(target.snapshot.filename);
      await refreshStatus();
      handleRestoreResult(res);
    } catch (err) {
      setFeedback({ tone: "error", text: err instanceof Error ? err.message : "還原失敗" });
    } finally {
      setBusyAction(null);
    }
  };

  const snapshots = status?.snapshots ?? [];

  return (
    <div className="space-y-3 text-xs">
      <div className="px-3 py-2 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[11px] font-semibold text-[var(--wasat-text-muted)]">
        資料庫 <span className="font-mono text-[var(--wasat-text)]">{formatBackupBytes(status?.db_size_bytes ?? 0)}</span> · 自動收錄梗圖{" "}
        <span className="font-mono text-[var(--wasat-text)]">{status?.stickers_count ?? 0}</span> 張 · 每日自動保留最近{" "}
        <span className="font-mono text-[var(--wasat-text)]">{status?.retention_count ?? 7}</span> 份本地快照
      </div>

      <div className="space-y-1.5">
        <label className="flex flex-col gap-0.5 px-3 py-2 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] cursor-pointer select-none">
          <span className="inline-flex items-center gap-2 font-bold text-[var(--wasat-text)]">
            <input type="checkbox" checked={includeSecrets} onChange={(e) => setIncludeSecrets(e.target.checked)} className="w-3.5 h-3.5 rounded cursor-pointer" />
            <span>保留已加密的 API 金鑰與外部連線設定</span>
          </span>
          <span className="pl-5 text-[11px] text-[var(--wasat-text-muted)]">跨電腦還原若未保留同組加密金鑰，還原後重填 API Key 即可。</span>
        </label>

        <label className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-[var(--wasat-surface)] border border-[var(--wasat-border)] cursor-pointer select-none">
          <span className="inline-flex items-center gap-2 font-bold text-[var(--wasat-text)]">
            <input type="checkbox" checked={includeAttachments} onChange={(e) => setIncludeAttachments(e.target.checked)} className="w-3.5 h-3.5 rounded cursor-pointer" />
            <span>一併打包對話上傳的圖片與 PDF 附件</span>
          </span>
          <span className="text-[11px] font-mono text-[var(--wasat-text-muted)]">
            {status?.attachments_count ?? 0} 檔 · 約 {formatBackupBytes(status?.attachments_size_bytes ?? 0)}
          </span>
        </label>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button type="button" disabled={busyAction !== null} onClick={() => void handleExport()} className="px-3.5 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold inline-flex items-center gap-1.5 shadow-sm disabled:opacity-50 transition-colors">
          <Download className="w-3.5 h-3.5" />
          <span>{busyAction === "export" ? "打包下載中..." : "📦 下載完整備份 (.zip)"}</span>
        </button>
        <button type="button" disabled={busyAction !== null} onClick={() => void handleSnapshot()} className="px-3 py-2 rounded-xl bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] border border-[var(--wasat-border)] text-[var(--wasat-text)] font-bold inline-flex items-center gap-1.5 disabled:opacity-50 transition-colors">
          <Camera className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
          <span>{busyAction === "snapshot" ? "建立中..." : "立即拍本地快照"}</span>
        </button>
        <button type="button" disabled={busyAction !== null} onClick={() => fileInputRef.current?.click()} className="px-3 py-2 rounded-xl bg-[var(--wasat-surface)] hover:bg-[var(--wasat-accent-soft)] border border-[var(--wasat-border)] text-[var(--wasat-text)] font-bold inline-flex items-center gap-1.5 disabled:opacity-50 transition-colors">
          <Upload className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
          <span>{busyAction === "restore" ? "還原中..." : "從備份還原 (.zip / .db)"}</span>
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept=".zip,.db"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) setPendingRestore({ kind: "file", file, label: file.name });
          }}
        />
      </div>

      {feedback && (
        <div
          className={`p-2.5 rounded-xl border flex flex-wrap items-center justify-between gap-2 font-semibold ${
            feedback.tone === "success"
              ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
              : feedback.tone === "warning"
              ? "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800"
              : "bg-rose-50 text-rose-600 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-800"
          }`}
        >
          <span className="inline-flex items-center gap-1.5">
            {feedback.tone === "success" ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <AlertTriangle className="w-4 h-4 shrink-0" />}
            <span>{feedback.text}</span>
          </span>
          {feedback.suggestReload && (
            <button type="button" onClick={() => window.location.reload()} className="px-2.5 py-1 rounded-lg bg-white/80 dark:bg-black/25 border border-current/25 text-[11px] font-bold inline-flex items-center gap-1 hover:opacity-90">
              <RefreshCw className="w-3 h-3" />
              <span>重新整理頁面</span>
            </button>
          )}
        </div>
      )}

      <SettingsAccordionItem compact title="本機每日自動快照（最近 7 份）" icon={<History className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />} badge={`${snapshots.length} 份`} badgeTone={snapshots.length > 0 ? "success" : "muted"}>
        {snapshots.length === 0 ? (
          <p className="text-[11px] text-[var(--wasat-text-muted)] py-2 text-center">尚無本機快照，系統每日 04:15 會自動建立，也可點擊上方「立即拍本地快照」。</p>
        ) : (
          <div className="space-y-1.5">
            {snapshots.map((snap) => (
              <div key={snap.filename} className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-[var(--wasat-surface)] border border-[var(--wasat-border)]">
                <div className="min-w-0 flex items-center gap-2">
                  <Archive className="w-3.5 h-3.5 text-[var(--wasat-text-muted)] shrink-0" />
                  <div className="min-w-0">
                    <div className="font-mono text-[11px] font-bold text-[var(--wasat-text)] truncate">{snap.filename}</div>
                    <div className="text-[10px] text-[var(--wasat-text-muted)]">
                      {formatSnapshotTime(snap.created_at)} · {formatBackupBytes(snap.size_bytes)} · {snap.kind === "pre_restore" ? "還原前保護" : "每日自動"}
                    </div>
                  </div>
                </div>
                <button type="button" disabled={busyAction !== null} onClick={() => setPendingRestore({ kind: "snapshot", snapshot: snap, label: snap.filename })} className="px-2.5 py-1 rounded-lg border border-[var(--wasat-border)] hover:border-[#D97757]/50 hover:text-[#D97757] text-[11px] font-bold inline-flex items-center gap-1 shrink-0 transition-colors">
                  <RotateCcw className="w-3 h-3" />
                  <span>還原</span>
                </button>
              </div>
            ))}
          </div>
        )}
      </SettingsAccordionItem>

      <BackupRestoreConfirmModal label={pendingRestore?.label ?? null} onCancel={() => setPendingRestore(null)} onConfirm={() => void handleConfirmRestore()} />
    </div>
  );
};
