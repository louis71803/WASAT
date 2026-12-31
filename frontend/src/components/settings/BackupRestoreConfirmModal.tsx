import React from "react";
import { createPortal } from "react-dom";
import { AlertTriangle } from "lucide-react";

interface Props {
  label: string | null;
  onCancel: () => void;
  onConfirm: () => void;
}

export const BackupRestoreConfirmModal: React.FC<Props> = ({ label, onCancel, onConfirm }) => {
  if (!label) return null;
  return createPortal(
    <div className="fixed inset-0 z-[90] flex items-center justify-center bg-black/45 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-2xl bg-[#FFFDF9] dark:bg-[#231F1C] border border-[#D97757]/40 shadow-2xl p-5 space-y-3.5 text-[var(--wasat-text)]">
        <div className="flex items-center gap-2 text-sm font-extrabold">
          <AlertTriangle className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
          <span>確認從備份還原資料？</span>
        </div>
        <p className="text-xs leading-relaxed text-[var(--wasat-text-muted)]">
          即將還原 <span className="font-mono font-bold text-[var(--wasat-text)]">{label}</span>。還原前會先自動存一份快照（
          <code className="font-mono">pre-restore-*.db</code>）保障原資料不遺失。
        </p>
        <div className="flex justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={onCancel}
            className="px-3.5 py-1.5 rounded-xl border border-[var(--wasat-border)] text-xs font-bold text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
          >
            取消
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className="px-3.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold shadow-sm"
          >
            確認還原
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
};
