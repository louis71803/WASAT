import React, { useState, useEffect } from "react";
import type { DiaryEntryResponse, DiaryEntryCreate } from "@/api/diary";
import { SimpleMarkdown } from "@/components/common/SimpleMarkdown";
import { Save, Trash2, Calendar, Smile, Tag, Eye, Edit3, Sparkles, MessageCircleHeart } from "lucide-react";

function getLocalTodayIso(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

interface Props {
  entry: DiaryEntryResponse | null;
  onSave: (payload: DiaryEntryCreate) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
  onRequestFeedback?: (id: number) => Promise<void>;
  isNew: boolean;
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
}) => {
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
      const tags = tagsInput
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      await onSave({
        title: title.trim(),
        entry_date: entryDate,
        mood,
        content: content.trim(),
        tags,
      });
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
    try {
      await onRequestFeedback(entry.id);
    } finally {
      setRequestingFeedback(false);
    }
  };

  return (
    <div className="flex flex-col h-full bg-white dark:bg-slate-900">
      <form onSubmit={handleSave} className="flex flex-col h-full">
        {/* Top Action Bar */}
        <div className="p-3 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2 min-w-0">
            <div className="flex items-center gap-1 text-xs text-slate-500 font-mono shrink-0">
              <Calendar className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              <input
                type="date"
                value={entryDate}
                onChange={(e) => setEntryDate(e.target.value)}
                className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs font-mono focus:outline-none"
                required
              />
            </div>

            <div className="flex items-center gap-1 shrink-0">
              <Smile className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              <select
                value={mood}
                onChange={(e) => setMood(e.target.value)}
                className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs focus:outline-none"
              >
                {MOODS.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>

            {entry?.source === "auto_digest" && (
              <span className="px-2 py-0.5 rounded-full text-[11px] font-bold whitespace-nowrap shrink-0 bg-amber-100/80 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300 border border-amber-200/80 dark:border-amber-800/60">
                ✨ 自動日誌
              </span>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setPreview(!preview)}
              className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 shrink-0"
              title={preview ? "切換至編輯模式" : "預覽 Markdown"}
            >
              {preview ? <Edit3 className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
            </button>

            {entry && (
              <button
                type="button"
                onClick={handleDelete}
                className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-400 hover:text-rose-500 shrink-0"
                title="刪除日記"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            )}

            <button
              type="submit"
              disabled={saving || !content.trim()}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold shadow-sm disabled:opacity-50 shrink-0 whitespace-nowrap"
            >
              <Save className="w-3.5 h-3.5 shrink-0" />
              <span>{saving ? "儲存中..." : "儲存日記"}</span>
            </button>
          </div>
        </div>

        {/* Title and tags */}
        <div className="p-4 border-b border-slate-100 dark:border-slate-800/80 space-y-2">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="日記標題（選填）..."
            className="w-full text-base font-extrabold bg-transparent border-none focus:outline-none placeholder-slate-400 text-slate-900 dark:text-slate-100"
          />

          <div className="flex items-center gap-1.5 text-xs text-slate-400">
            <Tag className="w-3 h-3 text-slate-400 shrink-0" />
            <input
              type="text"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
              placeholder="標籤（逗號分隔，例如：思考, 工作, 散步）"
              className="w-full bg-transparent border-none text-xs focus:outline-none placeholder-slate-400 text-slate-600 dark:text-slate-300"
            />
          </div>
        </div>

        {/* Content / Markdown Preview */}
        <div className="flex-1 p-4 overflow-y-auto min-h-[140px]">
          {preview ? (
            <SimpleMarkdown
              content={content || "（無內容）"}
              className="space-y-1.5 text-xs text-slate-800 dark:text-slate-200"
            />
          ) : (
            <textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="寫下今天發生的事、想法或心情（支援 Markdown）..."
              className="w-full h-full min-h-[120px] resize-none bg-transparent border-none focus:outline-none text-xs leading-relaxed text-slate-800 dark:text-slate-200 placeholder-slate-400"
            />
          )}
        </div>

        {/* Standalone Companion Margin Feedback Card (never mixed into diary content) */}
        {entry && (
          <div className="mx-4 mb-4 p-3.5 rounded-xl bg-amber-50/70 dark:bg-amber-950/20 border border-amber-200/70 dark:border-amber-900/50 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 text-xs font-extrabold text-amber-800 dark:text-amber-300">
                <MessageCircleHeart className="w-3.5 h-3.5" />
                <span>💬 夥伴頁邊批註</span>
                {entry.feedback_updated_at && (
                  <span className="text-[10px] font-mono font-normal text-amber-600/80 dark:text-amber-400/70">
                    ({entry.feedback_updated_at.slice(0, 16).replace("T", " ")})
                  </span>
                )}
              </div>
              {onRequestFeedback && (
                <button
                  type="button"
                  onClick={handleAskFeedback}
                  disabled={requestingFeedback}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 text-amber-700 dark:text-amber-300 border border-amber-400/40 text-[11px] font-bold disabled:opacity-50"
                >
                  <Sparkles className="w-3 h-3" />
                  <span>{requestingFeedback ? "夥伴閱讀中..." : "✨ 請夥伴看看"}</span>
                </button>
              )}
            </div>
            {entry.agent_feedback ? (
              <p className="text-xs leading-relaxed whitespace-pre-wrap text-slate-700 dark:text-slate-200">
                {entry.agent_feedback}
              </p>
            ) : (
              <p className="text-[11px] text-amber-700/70 dark:text-amber-300/60">
                尚無批註。點擊「✨ 請夥伴看看」，讓夥伴在頁邊留下溫暖回應（絕不更動你的日記原文）。
              </p>
            )}
          </div>
        )}
      </form>
    </div>
  );
};
