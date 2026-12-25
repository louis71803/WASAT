import React from "react";
import { Sparkles, Trash2 } from "lucide-react";
import { PersonaAvatarBindField } from "./PersonaAvatarBindField";

interface Props {
  selectedId: number | "new" | null;
  name: string;
  contentMd: string;
  isActive: boolean;
  avatarPackId: string;
  canDelete: boolean;
  errMsg: string | null;
  onChangeName: (v: string) => void;
  onChangeContentMd: (v: string) => void;
  onChangeActive: (v: boolean) => void;
  onChangeAvatarPackId: (v: string) => void;
  onDelete: () => void;
}

export const PersonaEditorForm: React.FC<Props> = ({
  selectedId,
  name,
  contentMd,
  isActive,
  avatarPackId,
  canDelete,
  errMsg,
  onChangeName,
  onChangeContentMd,
  onChangeActive,
  onChangeAvatarPackId,
  onDelete,
}) => {
  return (
    <div className="flex-1 flex flex-col p-6 overflow-hidden space-y-3.5">
      {errMsg && (
        <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300 text-xs font-semibold">
          {errMsg}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 flex-1 max-w-md">
          <label className="text-xs font-bold text-[var(--wasat-text)] whitespace-nowrap">
            人設名稱：
          </label>
          <input
            type="text"
            value={name}
            onChange={(e) => onChangeName(e.target.value)}
            className="flex-1 px-3 py-1.5 text-xs font-medium rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#F7F3EB]/85 dark:bg-[#2A2622] text-[var(--wasat-text)] focus:outline-none focus:ring-2 focus:ring-[#D97757]/30"
          />
        </div>

        <div className="flex items-center gap-3">
          <label className="flex items-center gap-1.5 text-xs font-medium text-[var(--wasat-text)] cursor-pointer">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => onChangeActive(e.target.checked)}
              className="rounded accent-[#D97757]"
            />
            <span>設為目前啟用人設</span>
          </label>

          {typeof selectedId === "number" && (
            <button
              type="button"
              onClick={onDelete}
              disabled={!canDelete}
              title={canDelete ? "刪除此人設" : "至少需保留 1 筆系統人設，無法刪除最後一筆"}
              className="px-2.5 py-1.5 rounded-xl border border-rose-200 dark:border-rose-900/60 text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/50 text-xs font-bold flex items-center gap-1 disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>刪除人設</span>
            </button>
          )}
        </div>
      </div>

      <PersonaAvatarBindField value={avatarPackId} onChange={onChangeAvatarPackId} />

      <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-[var(--wasat-text-muted)]">
        <span className="flex items-center gap-1 font-semibold">
          <Sparkles className="w-3 h-3 text-[#D97757] dark:text-[#E88D6D]" /> 點擊插入變數：
        </span>
        {(["{{USER_NAME}}", "{{BOT_NAME}}"] as const).map((tag) => (
          <button
            key={tag}
            type="button"
            onClick={() => onChangeContentMd(contentMd + tag)}
            className="px-2 py-0.5 rounded-lg bg-[var(--wasat-surface-muted)] hover:bg-[var(--wasat-accent-soft)] hover:text-[#C46344] dark:hover:text-[#E88D6D] border border-[var(--wasat-border)] transition-colors font-mono"
          >
            {tag}
          </button>
        ))}
      </div>

      <div className="flex-1 flex flex-col min-h-0">
        <textarea
          value={contentMd}
          onChange={(e) => onChangeContentMd(e.target.value)}
          placeholder="在此編輯人設 Markdown 提示詞..."
          className="flex-1 w-full p-4 rounded-2xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#F7F3EB]/60 dark:bg-[#191614]/80 text-[var(--wasat-text)] font-mono text-xs leading-relaxed resize-none focus:outline-none focus:ring-2 focus:ring-[#D97757]/30"
        />
      </div>
    </div>
  );
};
