import React, { useState, useEffect } from "react";
import { createPortal } from "react-dom";
import { X, Save, Check, BookOpen } from "lucide-react";
import { agentApi, type PersonaResponse } from "@/api/agent";
import { listLoreEntries } from "@/api/livingCompanion";
import { PersonaEditorForm } from "./PersonaEditorForm";
import { PersonaListSidebar } from "./PersonaListSidebar";
import { PersonaLorebookPanel } from "./PersonaLorebookPanel";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  personas: PersonaResponse[];
  onRefresh: () => Promise<void>;
  onPersonaSwitched: (
    persona: PersonaResponse,
    options?: { syncAvatar?: boolean; activateIfNeeded?: boolean }
  ) => Promise<void>;
}

const NEW_PERSONA_TEMPLATE = `# Identity
You are **{{BOT_NAME}}**, a warm and attentive personal companion for **{{USER_NAME}}**.

## Style & Rules
- Always match the user's input language.
- Keep responses concise, supportive, and structured.
- Follow the 2-turn HITL accounting confirmation rule strictly.
`;

export const PersonaEditorModal: React.FC<Props> = ({
  isOpen, onClose, personas, onRefresh, onPersonaSwitched,
}) => {
  const [selectedId, setSelectedId] = useState<number | "new" | null>(null);
  const [editorTab, setEditorTab] = useState<"soul" | "lore">("soul");
  const [loreCount, setLoreCount] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [contentMd, setContentMd] = useState("");
  const [isActive, setIsActive] = useState(false);
  const [avatarPackId, setAvatarPackId] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [importingTwins, setImportingTwins] = useState(false);
  const [importFeedback, setImportFeedback] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setErrMsg(null);
    setImportFeedback(null);
    setEditorTab("soul");
    const activeP = personas.find((p) => p.is_active) || personas[0];
    if (activeP) {
      setSelectedId(activeP.id);
      setName(activeP.name);
      setContentMd(activeP.content_md);
      setIsActive(activeP.is_active);
      setAvatarPackId(activeP.avatar_pack_id ?? "");
    }
  }, [isOpen, personas]);

  useEffect(() => {
    if (!isOpen || typeof selectedId !== "number") {
      setLoreCount(null);
      return;
    }
    let cancelled = false;
    void listLoreEntries(selectedId)
      .then((rows) => { if (!cancelled) setLoreCount(rows.length); })
      .catch(() => { if (!cancelled) setLoreCount(null); });
    return () => { cancelled = true; };
  }, [isOpen, selectedId]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => { if (e.key === "Escape" && isOpen) onClose(); };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleSelectPersona = (p: PersonaResponse) => {
    setSelectedId(p.id);
    setName(p.name);
    setContentMd(p.content_md);
    setIsActive(p.is_active);
    setAvatarPackId(p.avatar_pack_id ?? "");
    setSavedSuccess(false);
    setErrMsg(null);
  };

  const handleStartNewPersona = () => {
    setSelectedId("new");
    setEditorTab("soul");
    setName("自訂新夥伴人設");
    setContentMd(NEW_PERSONA_TEMPLATE);
    setIsActive(true);
    setAvatarPackId("");
    setSavedSuccess(false);
    setErrMsg(null);
  };

  const handleSave = async () => {
    if (!name.trim() || !contentMd.trim()) return;
    setIsSaving(true);
    setSavedSuccess(false);
    setErrMsg(null);
    const normalizedPackId = avatarPackId.trim() ? avatarPackId.trim() : null;
    try {
      let saved: PersonaResponse | null = null;
      if (selectedId === "new") {
        saved = await agentApi.createPersona({
          name: name.trim(), content_md: contentMd, is_active: isActive, avatar_pack_id: normalizedPackId,
        });
        setSelectedId(saved.id);
      } else if (typeof selectedId === "number") {
        saved = await agentApi.updatePersona(selectedId, {
          name: name.trim(), content_md: contentMd, is_active: isActive, avatar_pack_id: normalizedPackId,
        });
      }
      if (saved && saved.is_active) {
        await onPersonaSwitched(saved, { syncAvatar: true, activateIfNeeded: false });
      } else {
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
    const wasActive = personas.find((p) => p.id === selectedId)?.is_active ?? false;
    try {
      await agentApi.deletePersona(selectedId);
      if (wasActive) {
        const fresh = await agentApi.getPersonas();
        const nextActive = fresh.find((p) => p.is_active) ?? fresh[0];
        if (nextActive) {
          await onPersonaSwitched(nextActive, { syncAvatar: Boolean(nextActive.avatar_pack_id), activateIfNeeded: false });
          return;
        }
      }
      await onRefresh();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "刪除失敗");
    }
  };

  const handleImportTwins = async () => {
    setImportingTwins(true);
    setImportFeedback(null);
    setErrMsg(null);
    try {
      const res = await agentApi.importOfficialTwins();
      await onRefresh();
      setImportFeedback(res.created.length > 0 ? `已匯入：${res.created.map((p) => p.name).join("、")}` : "官方雙胞胎已存在，未覆蓋現有設定");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "匯入官方雙胞胎失敗");
    } finally {
      setImportingTwins(false);
    }
  };

  const tabBtn = (active: boolean) =>
    `px-3 py-1 rounded-lg text-xs font-bold transition-colors ${
      active
        ? "bg-[#FFFDF9] dark:bg-[#2A2622] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
        : "text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)]"
    }`;

  return createPortal(
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-[#151311]/55 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-[#FFFDF9] dark:bg-[#211E1B] w-full max-w-4xl h-[85vh] rounded-3xl border border-[#DFD4C4] dark:border-[#3A342E] shadow-2xl flex flex-col overflow-hidden">
        <div className="px-6 py-4 border-b border-dashed border-[var(--wasat-border)] flex items-center justify-between bg-[var(--wasat-surface-muted)]/55">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] flex items-center justify-center">
              <BookOpen className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-[var(--wasat-text)]">夥伴人設與外觀綁定管理 (Persona Editor)</h2>
              <p className="text-[11px] text-[var(--wasat-text-muted)]">新增、切換人設或綁定專屬 2.5D 外觀，切換後立即啟用該夥伴專屬對話與相處策略</p>
            </div>
          </div>
          <button type="button" onClick={onClose} className="p-2 rounded-xl text-[var(--wasat-text-muted)] hover:text-[var(--wasat-text)] hover:bg-[var(--wasat-surface-muted)] transition-colors">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex-1 flex overflow-hidden">
          <PersonaListSidebar
            personas={personas} selectedId={selectedId} onStartNew={handleStartNewPersona}
            onSelect={handleSelectPersona} onImportTwins={handleImportTwins}
            importingTwins={importingTwins} importFeedback={importFeedback}
          />
          <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
            {typeof selectedId === "number" && (
              <div className="px-5 pt-3 pb-2 border-b border-dashed border-[var(--wasat-border)] bg-[#FAF6F0]/45 dark:bg-[#1C1917]/50">
                <div className="inline-flex p-1 rounded-xl bg-[#EFEAE0] dark:bg-[#181513] border border-[#E6DCCE] dark:border-[#342F2A] gap-1">
                  <button type="button" onClick={() => setEditorTab("soul")} className={tabBtn(editorTab === "soul")}>
                    基本設定與 SOUL
                  </button>
                  <button type="button" onClick={() => setEditorTab("lore")} className={tabBtn(editorTab === "lore")}>
                    📖 世界觀彩蛋{loreCount !== null ? ` (${loreCount})` : ""}
                  </button>
                </div>
              </div>
            )}
            {typeof selectedId === "number" && editorTab === "lore" ? (
              <PersonaLorebookPanel personaId={selectedId} personaName={name} onCountChange={setLoreCount} />
            ) : (
              <PersonaEditorForm
                selectedId={selectedId} name={name} contentMd={contentMd} isActive={isActive}
                avatarPackId={avatarPackId} canDelete={typeof selectedId === "number" && personas.length > 1}
                errMsg={errMsg} onChangeName={setName} onChangeContentMd={setContentMd}
                onChangeActive={setIsActive} onChangeAvatarPackId={setAvatarPackId} onDelete={handleDelete}
              />
            )}
          </div>
        </div>

        <div className="px-6 py-3.5 border-t border-dashed border-[var(--wasat-border)] flex items-center justify-between bg-[var(--wasat-surface-muted)]/55">
          <div className="text-[11px] text-[var(--wasat-text-muted)]">
            {personas.length <= 1 ? "系統至少需保留 1 筆人設" : "按 Esc 關閉視窗"}
          </div>
          <div className="flex items-center gap-3">
            {savedSuccess && (
              <span className="text-xs font-semibold text-[#4F8A6E] dark:text-[#6EB08F] flex items-center gap-1">
                <Check className="w-3.5 h-3.5" /> 儲存成功！
              </span>
            )}
            <button type="button" onClick={onClose} className="px-4 py-2 rounded-xl border border-[var(--wasat-border)] text-xs font-semibold text-[var(--wasat-text-muted)] hover:bg-[var(--wasat-surface-muted)]">
              關閉
            </button>
            {editorTab === "soul" && (
              <button
                type="button" onClick={handleSave} disabled={isSaving || !name.trim()}
                className="px-5 py-2 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white text-xs font-bold flex items-center gap-1.5 shadow-sm disabled:opacity-50"
              >
                <Save className="w-3.5 h-3.5" />
                <span>{isSaving ? "儲存中..." : selectedId === "new" ? "建立新人設" : "儲存人設變更"}</span>
              </button>
            )}
          </div>
        </div>
      </div>
    </div>,
    document.body
  );
};
