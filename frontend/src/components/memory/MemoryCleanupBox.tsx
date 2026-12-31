import React from "react";

interface Props {
  personaName: string;
  cleanAutoDigests: boolean;
  cleaning: boolean;
  onChangeCleanAutoDigests: (checked: boolean) => void;
  onCancel: () => void;
  onConfirm: () => void;
}

export const MemoryCleanupBox: React.FC<Props> = ({
  personaName,
  cleanAutoDigests,
  cleaning,
  onChangeCleanAutoDigests,
  onCancel,
  onConfirm,
}) => {
  return (
    <div className="p-2.5 rounded-xl bg-[#D97757]/10 dark:bg-[#E88D6D]/[0.12] border border-[#D97757]/30 dark:border-[#E88D6D]/30 space-y-2 text-[10px]">
      <p className="text-[var(--wasat-text)] leading-relaxed">
        僅整理「<strong>{personaName}</strong>」的重複與停用策略，不動其他夥伴；
        <strong>絕不動手動鎖定記憶與手寫日記</strong>。
      </p>
      <label className="flex items-center gap-1.5 text-[var(--wasat-text-muted)] cursor-pointer">
        <input
          type="checkbox"
          checked={cleanAutoDigests}
          onChange={(e) => onChangeCleanAutoDigests(e.target.checked)}
          className="w-3.5 h-3.5 rounded accent-[#D97757]"
        />
        <span>一併清除舊自動日誌（auto_digest）</span>
      </label>
      <div className="flex justify-end gap-1.5">
        <button
          type="button"
          onClick={onCancel}
          className="px-2 py-1 rounded-lg bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] font-semibold hover:text-[var(--wasat-text)]"
        >
          取消
        </button>
        <button
          type="button"
          disabled={cleaning}
          onClick={onConfirm}
          className="px-2.5 py-1 rounded-lg bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold disabled:opacity-50"
        >
          {cleaning ? "清理中..." : "確認安全整理"}
        </button>
      </div>
    </div>
  );
};
