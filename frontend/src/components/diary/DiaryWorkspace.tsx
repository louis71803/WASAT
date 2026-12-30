import React, { useEffect, useState } from "react";
import {
  Edit3,
  Eye,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  Save,
  Tag,
  Trash2,
} from "lucide-react";
import type { DiaryEntryCreate, DiaryEntryResponse } from "@/api/diary";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";
import { WarmDatePicker } from "@/components/common/WarmDatePicker";
import { WarmSelect } from "@/components/common/WarmSelect";
import { DiaryMarginFeedbackCard } from "@/components/diary/DiaryMarginFeedbackCard";
import { useAvatarStore } from "@/stores/useAvatarStore";

function getLocalTodayIso(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

interface Props {
  entry: DiaryEntryResponse | null;
  onSave: (payload: DiaryEntryCreate) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
  onRequestFeedback?: (id: number) => Promise<void>;
  isNew: boolean;
  leftSidebarOpen?: boolean;
  rightSidebarOpen?: boolean;
  onToggleLeftSidebar?: () => void;
  onToggleRightSidebar?: () => void;
}

const MOODS = [
  { id: "happy", label: "開心 😊" },
  { id: "calm", label: "平靜 🌿" },
  { id: "excited", label: "熱血 🎉" },
  { id: "tired", label: "疲憊 🥱" },
  { id: "sad", label: "低落 😢" },
  { id: "neutral", label: "日常 😐" },
];

export const DiaryWorkspace: React.FC<Props> = ({
  entry,
  onSave,
  onDelete,
  onRequestFeedback,
  isNew,
  leftSidebarOpen = true,
  rightSidebarOpen = true,
  onToggleLeftSidebar,
  onToggleRightSidebar,
}) => {
  const activePack = useAvatarStore((s) => s.activePack);
  const chatStageExpanded = useAvatarStore((s) => s.chatStageExpanded);
  const showDesktopStage = Boolean(activePack && chatStageExpanded);
  const isPureWritingMode = !leftSidebarOpen && !rightSidebarOpen;

  const [title, setTitle] = useState("");
  const [entryDate, setEntryDate] = useState("");
  const [mood, setMood] = useState("neutral");
  const [content, setContent] = useState("");
  const [tagsInput, setTagsInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [requestingFeedback, setRequestingFeedback] = useState(false);
  const [preview, setPreview] = useState(false);

  useEffect(() => {
    if (entry) {
      setTitle(entry.title || "");
      setEntryDate(entry.entry_date);
      setMood(entry.mood || "neutral");
      setContent(entry.content || "");
      setTagsInput((entry.tags || []).join(", "));
    } else {
      setTitle("");
      setEntryDate(getLocalTodayIso());
      setMood("neutral");
      setContent("");
      setTagsInput("");
    }
    setPreview(false);
  }, [entry, isNew]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!content.trim()) return;
    setSaving(true);
    try {
      const tags = tagsInput.split(",").map((t) => t.trim()).filter(Boolean);
      await onSave({ title: title.trim(), entry_date: entryDate || getLocalTodayIso(), mood, content: content.trim(), tags });
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!entry) return;
    if (window.confirm("確定要刪除這篇日記嗎？此操作無法還原。")) {
      await onDelete(entry.id);
    }
  };

  const handleAskFeedback = async () => {
    if (!entry || !onRequestFeedback || requestingFeedback) return;
    setRequestingFeedback(true);
    useAvatarStore.getState().setAgentThinking(true);
    let succeeded = false;
    try {
      await onRequestFeedback(entry.id);
      succeeded = true;
    } finally {
      setRequestingFeedback(false);
      useAvatarStore.getState().setAgentThinking(false);
      if (succeeded) {
        useAvatarStore.getState().applyServerAvatarCue({
          expression: "smile",
          motion: "Nod",
          loop: null,
          fx: {},
          outer_particle: "none",
          hold_ms: 4200,
          confidence: 0.9,
          source: "heuristic",
          latency_ms: 0,
        });
      }
    }
  };

  return (
    <div
      data-diary-card="true"
      className={`relative wasat-pane rounded-2xl flex flex-col min-w-0 h-full ${
        isPureWritingMode ? "w-full max-w-3xl mx-auto" : "flex-1"
      }`}
    >
      <form onSubmit={handleSave} className="flex flex-col h-full">
        <div className="px-4 py-2.5 border-b border-dashed border-[var(--wasat-border)] rounded-t-2xl flex items-center justify-between gap-2 min-w-0">
          {onToggleLeftSidebar && (
            <button
              type="button"
              onClick={onToggleLeftSidebar}
              title={leftSidebarOpen ? "收合左側歷史日記欄" : "展開左側歷史日記欄"}
              aria-label="收合或展開左側歷史日記欄"
              className="hidden md:inline-flex items-center justify-center w-7 h-7 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:border-[#D97757]/45 transition-colors shrink-0"
            >
              {leftSidebarOpen ? <PanelLeftClose className="w-3.5 h-3.5" /> : <PanelLeftOpen className="w-3.5 h-3.5" />}
            </button>
          )}

          <div className="flex items-center gap-1.5 min-w-0 flex-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
            <WarmDatePicker
              compact
              value={entryDate}
              onChange={(ymd) => { if (ymd) setEntryDate(ymd); }}
              className="shrink-0"
            />

            <WarmSelect
              size="sm"
              ariaLabel="日記心情"
              value={mood}
              options={MOODS.map((m) => ({ value: m.id, label: m.label }))}
              onChange={setMood}
              className="w-[104px] shrink-0"
            />

            {entry?.source === "auto_digest" && (
              <span className="px-2 py-0.5 rounded-full text-[11px] font-bold whitespace-nowrap shrink-0 bg-amber-100/80 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300 border border-amber-200/80 dark:border-amber-800/60">
                ✨ 自動日誌
              </span>
            )}
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={() => setPreview(!preview)}
              className="inline-flex items-center justify-center w-7 h-7 rounded-lg border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] shrink-0 transition-colors"
              title={preview ? "切換至編輯模式" : "預覽 Markdown"}
            >
              {preview ? <Edit3 className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
            </button>

            {entry && (
              <button
                type="button"
                onClick={handleDelete}
                className="inline-flex items-center justify-center w-7 h-7 rounded-lg border border-[var(--wasat-border)] text-[var(--wasat-text-muted)] hover:text-rose-500 shrink-0 transition-colors"
                title="刪除日記"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            )}

            <button
              type="submit"
              title="儲存日記"
              disabled={saving || !content.trim()}
              className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold shadow-sm disabled:opacity-50 shrink-0 whitespace-nowrap transition-colors"
            >
              <Save className="w-3.5 h-3.5 shrink-0" />
              <span>{saving ? "儲存中..." : "儲存"}</span>
            </button>

            {onToggleRightSidebar && (
              <button
                type="button"
                onClick={onToggleRightSidebar}
                title={rightSidebarOpen ? "收合右側記憶欄" : "展開右側記憶欄"}
                aria-label="收合或展開右側記憶欄"
                className="hidden lg:inline-flex items-center justify-center w-7 h-7 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:border-[#D97757]/45 transition-colors shrink-0"
              >
                {rightSidebarOpen ? <PanelRightClose className="w-3.5 h-3.5" /> : <PanelRightOpen className="w-3.5 h-3.5" />}
              </button>
            )}
          </div>
        </div>

        <div className="p-4 border-b border-[#EAE1D3] dark:border-[#342F2A]/80 space-y-2">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="日記標題（選填）..."
            className="w-full text-base font-extrabold bg-transparent border-none focus:outline-none placeholder-[var(--wasat-text-muted)] text-[var(--wasat-text)]"
          />
          <div className="flex items-center gap-1.5 text-xs text-[var(--wasat-text-muted)]">
            <Tag className="w-3 h-3 shrink-0" />
            <input
              type="text"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
              placeholder="標籤（逗號分隔，例如：思考, 工作, 散步）"
              className="w-full bg-transparent border-none text-xs focus:outline-none placeholder-[var(--wasat-text-muted)] text-[var(--wasat-text)]"
            />
          </div>
        </div>

        <div className="flex-1 p-4 overflow-y-auto min-h-[140px]">
          {preview ? (
            <SimpleMarkdown
              content={content || "（無內容）"}
              className="space-y-1.5 text-xs text-[var(--wasat-text)]"
            />
          ) : (
            <textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="寫下今天發生的事、想法或心情（支援 Markdown）..."
              className="w-full h-full min-h-[120px] resize-none bg-transparent border-none focus:outline-none text-xs leading-relaxed text-[var(--wasat-text)] placeholder-[var(--wasat-text-muted)]"
            />
          )}
        </div>

        {entry && (
          <DiaryMarginFeedbackCard
            entry={entry}
            showDesktopStage={showDesktopStage}
            requestingFeedback={requestingFeedback}
            onAskFeedback={onRequestFeedback ? () => void handleAskFeedback() : undefined}
          />
        )}
      </form>
    </div>
  );
};
