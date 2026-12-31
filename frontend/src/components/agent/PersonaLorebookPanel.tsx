import React, { useCallback, useEffect, useState } from "react";
import { Plus, Sparkles } from "lucide-react";
import {
  createLoreEntry,
  deleteLoreEntry,
  listLoreEntries,
  seedOfficialTwinsLore,
  updateLoreEntry,
  type LoreCreatePayload,
  type LoreEntryItem,
  type LoreUpdatePayload,
} from "@/api/livingCompanion";
import { LORE_TIME_SLOT_LABELS, LorebookEditModal } from "./LorebookEditModal";

interface Props {
  personaId: number;
  personaName: string;
  onCountChange?: (count: number) => void;
}

function isTwinPersonaName(name: string): boolean {
  const low = name.toLowerCase();
  return low.includes("castor") || low.includes("pollux") || name.includes("卡斯托耳") || name.includes("波魯克斯");
}

export const PersonaLorebookPanel: React.FC<Props> = ({ personaId, personaName, onCountChange }) => {
  const [entries, setEntries] = useState<LoreEntryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingEntry, setEditingEntry] = useState<LoreEntryItem | null>(null);

  const loadEntries = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listLoreEntries(personaId);
      setEntries(data);
      onCountChange?.(data.length);
    } catch { setEntries([]); }
    finally { setLoading(false); }
  }, [personaId, onCountChange]);

  useEffect(() => { void loadEntries(); }, [loadEntries]);

  const showToast = (msg: string) => {
    setFeedback(msg);
    window.setTimeout(() => setFeedback((cur) => (cur === msg ? null : cur)), 2400);
  };

  const handleToggleEnabled = async (e: React.MouseEvent, entry: LoreEntryItem) => {
    e.stopPropagation();
    const updated = await updateLoreEntry(entry.id, { enabled: !entry.enabled });
    setEntries((prev) => prev.map((x) => (x.id === entry.id ? updated : x)));
  };

  const handleSeedTwins = async () => {
    setSeeding(true);
    try {
      const res = await seedOfficialTwinsLore();
      await loadEntries();
      showToast(res.seeded > 0 ? `已補載 ${res.seeded} 條官方雙胞胎世界觀彩蛋` : "雙胞胎預設彩蛋皆已存在，無需重複補載");
    } finally { setSeeding(false); }
  };

  const runMutation = async (fn: () => Promise<unknown>, toast: string) => {
    await fn();
    await loadEntries();
    showToast(toast);
  };

  const showSeedBtn = isTwinPersonaName(personaName) || entries.length === 0;

  return (
    <div className="flex-1 overflow-y-auto p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <p className="text-[11px] text-[var(--wasat-text-muted)]">
          命中關鍵字或時段時自動靜默觸發（每輪最多 2 條，0 額外 Token）
        </p>
        <div className="flex items-center gap-2">
          {showSeedBtn && (
            <button
              type="button"
              onClick={() => void handleSeedTwins()}
              disabled={seeding}
              className="px-2.5 py-1.5 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FAF6F0] dark:bg-[#26221F] hover:border-[#D97757]/60 text-[11px] font-semibold text-[var(--wasat-text)] flex items-center gap-1 disabled:opacity-50"
            >
              <Sparkles className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
              <span>{seeding ? "補載中..." : "補載雙胞胎彩蛋"}</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => { setEditingEntry(null); setModalOpen(true); }}
            className="px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white text-xs font-bold flex items-center gap-1 shadow-sm"
          >
            <Plus className="w-3.5 h-3.5" /><span>新增彩蛋</span>
          </button>
        </div>
      </div>

      {feedback && (
        <div className="px-3 py-1.5 rounded-xl bg-[#4F8A6E]/[0.12] text-[#4F8A6E] dark:text-[#6EB08F] text-xs font-semibold">{feedback}</div>
      )}

      {loading ? (
        <p className="text-xs text-[var(--wasat-text-muted)] py-6 text-center">載入世界觀條目中...</p>
      ) : entries.length === 0 ? (
        <div className="p-6 rounded-2xl border border-dashed border-[#DFD4C4] dark:border-[#3A342E] bg-[#FAF6F0]/60 dark:bg-[#1C1917] text-center space-y-1.5">
          <p className="text-xs font-semibold text-[var(--wasat-text)]">尚未設定任何世界觀或情境彩蛋</p>
          <p className="text-[11px] text-[var(--wasat-text-muted)]">點擊右上角「+ 新增彩蛋」，讓夥伴在聊到特定關鍵字或深夜時自然帶出背景細節</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-2.5">
          {entries.map((entry) => {
            const isShared = entry.persona_id === null;
            return (
              <div
                key={entry.id}
                role="button"
                tabIndex={0}
                onClick={() => { setEditingEntry(entry); setModalOpen(true); }}
                onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setEditingEntry(entry); setModalOpen(true); } }}
                className={`p-3.5 rounded-2xl border transition-all cursor-pointer space-y-2 ${
                  entry.enabled
                    ? "bg-[#FAF6F0]/80 dark:bg-[#26221F] border-[#E6DCCE] dark:border-[#3A342E] hover:border-[#D97757]/60 dark:hover:border-[#E88D6D]/60"
                    : "bg-[#FAF6F0]/35 dark:bg-[#1C1917]/60 border-[#EAE1D3]/70 dark:border-[#302B27] opacity-65"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="text-xs font-bold text-[var(--wasat-text)] truncate">{entry.title}</span>
                    <span className={`px-1.5 py-0.5 rounded-full text-[10px] font-semibold shrink-0 ${isShared ? "bg-[#4F8A6E]/[0.12] text-[#4F8A6E] dark:text-[#6EB08F]" : "bg-[#D97757]/[0.12] text-[#D97757] dark:text-[#E88D6D]"}`}>
                      {isShared ? "全夥伴共用" : "專屬"}
                    </span>
                    {entry.time_slot && (
                      <span className="px-1.5 py-0.5 rounded-full text-[10px] font-medium bg-[#EFEAE0] dark:bg-[#332E2A] text-[var(--wasat-text-muted)] shrink-0">
                        {LORE_TIME_SLOT_LABELS[entry.time_slot]}
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={(e) => void handleToggleEnabled(e, entry)}
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold shrink-0 transition-colors ${entry.enabled ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] hover:bg-[#4F8A6E]/25" : "bg-[#EAE1D3] dark:bg-[#332E2A] text-[var(--wasat-text-muted)]"}`}
                  >
                    {entry.enabled ? "● 啟用中" : "○ 已停用"}
                  </button>
                </div>

                {entry.triggers.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {entry.triggers.map((kw) => (
                      <span key={kw} className="px-1.5 py-0.5 rounded-md text-[10px] bg-[#FFFDF9] dark:bg-[#1B1816] border border-[#E6DCCE] dark:border-[#3A342E] text-[var(--wasat-text-muted)]">#{kw}</span>
                    ))}
                  </div>
                )}

                <p className="text-[11px] text-[var(--wasat-text-muted)] leading-relaxed">{entry.content}</p>
              </div>
            );
          })}
        </div>
      )}

      <LorebookEditModal
        open={modalOpen}
        entry={editingEntry}
        personaId={personaId}
        personaName={personaName}
        onClose={() => setModalOpen(false)}
        onCreate={(p: LoreCreatePayload) => runMutation(() => createLoreEntry(p), "已新增世界觀彩蛋")}
        onUpdate={(id, p: LoreUpdatePayload) => runMutation(() => updateLoreEntry(id, p), "已更新世界觀彩蛋")}
        onDelete={(id) => runMutation(() => deleteLoreEntry(id), "已刪除世界觀彩蛋")}
      />
    </div>
  );
};
