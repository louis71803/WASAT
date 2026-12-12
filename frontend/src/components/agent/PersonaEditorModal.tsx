import React, { useState, useEffect } from "react";
import { X, Save, Check, Sparkles, BookOpen, Plus, Trash2 } from "lucide-react";
import { agentApi, type PersonaResponse } from "@/api/agent";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  personas: PersonaResponse[];
  onRefresh: () => Promise<void>;
}

const NEW_PERSONA_TEMPLATE = `# Identity
You are **{{BOT_NAME}}**, a warm and attentive personal companion for **{{USER_NAME}}**.

## Style & Rules
- Always match the user's input language.
- Keep responses concise, supportive, and structured.
- Follow the 2-turn HITL accounting confirmation rule strictly.
`;

export const PersonaEditorModal: React.FC<Props> = ({
  isOpen,
  onClose,
  personas,
  onRefresh,
}) => {
  const [selectedId, setSelectedId] = useState<number | "new" | null>(null);
  const [name, setName] = useState("");
  const [contentMd, setContentMd] = useState("");
  const [isActive, setIsActive] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setErrMsg(null);
    const activeP = personas.find((p) => p.is_active) || personas[0];
    if (activeP) {
      setSelectedId(activeP.id);
      setName(activeP.name);
      setContentMd(activeP.content_md);
      setIsActive(activeP.is_active);
    }
  }, [isOpen, personas]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleSelectPersona = (p: PersonaResponse) => {
    setSelectedId(p.id);
    setName(p.name);
    setContentMd(p.content_md);
    setIsActive(p.is_active);
    setSavedSuccess(false);
    setErrMsg(null);
  };

  const handleStartNewPersona = () => {
    setSelectedId("new");
    setName("自訂新助理人設");
    setContentMd(NEW_PERSONA_TEMPLATE);
    setIsActive(true);
    setSavedSuccess(false);
    setErrMsg(null);
  };

  const handleInsertTag = (tag: string) => {
    setContentMd((prev) => prev + tag);
  };

  const handleSave = async () => {
    if (!name.trim() || !contentMd.trim()) return;
    setIsSaving(true);
    setSavedSuccess(false);
    setErrMsg(null);
    try {
      if (selectedId === "new") {
        const created = await agentApi.createPersona({
          name: name.trim(),
          content_md: contentMd,
          is_active: isActive,
        });
        await onRefresh();
        setSelectedId(created.id);
      } else if (typeof selectedId === "number") {
        await agentApi.updatePersona(selectedId, {
          name: name.trim(),
          content_md: contentMd,
          is_active: isActive,
        });
        await onRefresh();
      }
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 2000);
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "儲存失敗");
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async () => {
    if (typeof selectedId !== "number" || personas.length <= 1) return;
    if (!window.confirm(`確定要刪除人設「${name}」嗎？`)) return;
    setErrMsg(null);
    try {
      await agentApi.deletePersona(selectedId);
      await onRefresh();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "刪除失敗");
    }
  };

  const canDelete = typeof selectedId === "number" && personas.length > 1;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white dark:bg-slate-900 w-full max-w-4xl h-[85vh] rounded-3xl border border-slate-200 dark:border-slate-800 shadow-2xl flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50/50 dark:bg-slate-800/40">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-indigo-600/10 dark:bg-indigo-400/10 text-indigo-600 dark:text-indigo-400 flex items-center justify-center">
              <BookOpen className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-slate-100">
                Agent 人設提示詞管理 (Persona Editor)
              </h2>
              <p className="text-[11px] text-slate-500">
                新增、切換或客製化助理語氣與行為規範，變更立即於下一次對話生效
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content Body */}
        <div className="flex-1 flex overflow-hidden">
          {/* Sidebar */}
          <div className="w-60 border-r border-slate-200 dark:border-slate-800 p-3 space-y-2 overflow-y-auto bg-slate-50/30 dark:bg-slate-950/20 flex flex-col">
            <button
              type="button"
              onClick={handleStartNewPersona}
              className="w-full py-2 px-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold flex items-center justify-center gap-1.5 shadow-sm"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>+ 新增人設</span>
            </button>

            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider px-2 block pt-1">
              人設清單 ({personas.length})
            </span>

            <div className="space-y-1 flex-1 overflow-y-auto">
              {personas.map((p) => (
                <button
                  key={p.id}
                  onClick={() => handleSelectPersona(p)}
                  className={`w-full text-left p-2.5 rounded-xl text-xs font-semibold flex items-center justify-between transition-all ${
                    selectedId === p.id
                      ? "bg-indigo-50 dark:bg-indigo-950/70 text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-800/80 shadow-sm"
                      : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                  }`}
                >
                  <span className="truncate">{p.name}</span>
                  {p.is_active && (
                    <span className="text-[9px] px-1.5 py-0.2 rounded-full bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300 font-bold shrink-0">
                      啟用中
                    </span>
                  )}
                </button>
              ))}
            </div>
          </div>

          {/* Main Editor */}
          <div className="flex-1 flex flex-col p-6 overflow-hidden space-y-4">
            {errMsg && (
              <div className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300 text-xs font-semibold">
                {errMsg}
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3 flex-1 max-w-md">
                <label className="text-xs font-bold text-slate-600 dark:text-slate-300 whitespace-nowrap">
                  人設名稱:
                </label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="flex-1 px-3 py-1.5 text-xs font-medium rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
                />
              </div>

              <div className="flex items-center gap-3">
                <label className="flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={isActive}
                    onChange={(e) => setIsActive(e.target.checked)}
                    className="rounded text-indigo-600 focus:ring-indigo-500"
                  />
                  <span>設為目前啟用人設</span>
                </label>

                {typeof selectedId === "number" && (
                  <button
                    type="button"
                    onClick={handleDelete}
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

            {/* Variable Injection Chips */}
            <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-500">
              <span className="flex items-center gap-1 font-semibold text-slate-400">
                <Sparkles className="w-3 h-3 text-amber-500" /> 點擊插入變數:
              </span>
              {(["{{USER_NAME}}", "{{BOT_NAME}}"] as const).map((tag) => (
                <button
                  key={tag}
                  type="button"
                  onClick={() => handleInsertTag(tag)}
                  className="px-2 py-0.5 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-indigo-50 dark:hover:bg-indigo-950/60 hover:text-indigo-600 dark:hover:text-indigo-300 border border-slate-200 dark:border-slate-700 transition-colors font-mono"
                >
                  {tag}
                </button>
              ))}
            </div>

            <div className="flex-1 flex flex-col min-h-0">
              <textarea
                value={contentMd}
                onChange={(e) => setContentMd(e.target.value)}
                placeholder="在此編輯人設 Markdown 提示詞..."
                className="flex-1 w-full p-4 rounded-2xl border border-slate-200 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-950/40 font-mono text-xs leading-relaxed resize-none focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-3.5 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50/50 dark:bg-slate-800/40">
          <div className="text-[11px] text-slate-400">
            {personas.length <= 1 ? "系統至少需保留 1 筆人設" : "按 Esc 關閉視窗"}
          </div>
          <div className="flex items-center gap-3">
            {savedSuccess && (
              <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 flex items-center gap-1">
                <Check className="w-3.5 h-3.5" /> 儲存成功！
              </span>
            )}
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              關閉
            </button>
            <button
              type="button"
              onClick={handleSave}
              disabled={isSaving || !name.trim()}
              className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              <span>
                {isSaving ? "儲存中..." : selectedId === "new" ? "建立新人設" : "儲存人設變更"}
              </span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
