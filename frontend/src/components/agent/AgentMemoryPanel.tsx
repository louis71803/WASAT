import React, { useState } from "react";
import { Search, Sparkles, ExternalLink } from "lucide-react";
import {
  agentApi,
  type MemorySearchHit,
  type PersonaResponse,
  type ProfileFactResponse,
} from "@/api/agent";
import { PersonaEditorModal } from "./PersonaEditorModal";
import { ProfileFactCard } from "./ProfileFactCard";
import { MemoryDreamingPanel } from "../memory/MemoryDreamingPanel";

interface Props {
  profileFacts: ProfileFactResponse[];
  personas: PersonaResponse[];
  switchingPersona?: boolean;
  onRefresh: () => Promise<void>;
  onPersonaSwitched: (
    persona: PersonaResponse,
    options?: { syncAvatar?: boolean; activateIfNeeded?: boolean }
  ) => Promise<void>;
}

const shortPackName = (packId?: string | null): string => {
  const clean = (packId ?? "").trim();
  if (!clean) return "";
  const parts = clean.split("/");
  return parts[parts.length - 1].replace(/\.iki$/i, "") || clean;
};

export const AgentMemoryPanel: React.FC<Props> = ({
  profileFacts,
  personas,
  switchingPersona = false,
  onRefresh,
  onPersonaSwitched,
}) => {
  const [sideTab, setSideTab] = useState<"profile" | "dreaming" | "search" | "persona">("profile");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchHits, setSearchHits] = useState<MemorySearchHit[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [isModalOpen, setIsModalOpen] = useState(false);

  const activePersona = personas.find((p) => p.is_active) || personas[0] || null;

  const handleUpdateFact = async (factId: number, factValue: string, category?: string) => {
    await agentApi.updateProfileFact(factId, { fact_value: factValue, category });
    await onRefresh();
  };

  const handleDeleteFact = async (factId: number, factKey: string) => {
    if (!window.confirm(`確定要刪除 L1 記憶「${factKey}」嗎？`)) return;
    await agentApi.deleteProfileFact(factId);
    await onRefresh();
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setSearchLoading(true);
    try {
      const hits = await agentApi.searchMemory(searchQuery.trim());
      setSearchHits(hits);
    } finally {
      setSearchLoading(false);
    }
  };

  return (
    <>
      <div className="w-72 shrink-0 wasat-pane rounded-2xl p-3.5 flex flex-col hidden lg:flex space-y-3">
        <div className="flex rounded-xl bg-[var(--wasat-surface-muted)] p-1 text-[11px] font-bold">
          {(
            [
              ["profile", "L1 畫像"],
              ["dreaming", "🌙 做夢"],
              ["search", "記憶檢索"],
              ["persona", "人設"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setSideTab(key)}
              className={`flex-1 py-1 rounded-lg transition-all ${
                sideTab === key
                  ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                  : "text-[var(--wasat-text-muted)]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {sideTab === "profile" && (
          <div className="space-y-2 overflow-y-auto max-h-[calc(100vh-12rem)] pr-1 text-xs">
            <span className="text-[10px] text-[var(--wasat-text-muted)] font-semibold block">
              行動驗證事實庫（全夥伴共用）
            </span>
            {profileFacts.length === 0 ? (
              <p className="text-[11px] text-[var(--wasat-text-muted)] py-4 text-center">
                尚無記錄畫像事實。
              </p>
            ) : (
              profileFacts.map((f) => (
                <ProfileFactCard
                  key={f.id}
                  fact={f}
                  onUpdate={handleUpdateFact}
                  onDelete={handleDeleteFact}
                />
              ))
            )}
          </div>
        )}

        {sideTab === "dreaming" && (
          <MemoryDreamingPanel activePersona={activePersona} onMemoryChanged={onRefresh} />
        )}

        {sideTab === "search" && (
          <div className="space-y-3 flex flex-col h-full text-xs">
            <form onSubmit={handleSearch} className="flex gap-1.5">
              <input
                type="text"
                placeholder="搜尋對話或夥伴名稱（例：拉麵、惠惠）..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="flex-1 px-2.5 py-1.5 text-xs rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)] text-[var(--wasat-text)]"
              />
              <button
                type="submit"
                className="p-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white"
                disabled={searchLoading}
              >
                <Search className="w-3.5 h-3.5" />
              </button>
            </form>
            <div className="flex-1 overflow-y-auto space-y-2 pr-1">
              {searchHits.map((h) => {
                const isDiary = h.source_type === "diary";
                const srcBadge = isDiary ? "📓 日記" : "💬 對話";
                const pct =
                  typeof h.similarity === "number" ? ` ${Math.round(h.similarity * 100)}%` : "";
                const matchLabel =
                  h.match_type === "hybrid"
                    ? `雙重命中${pct}`
                    : h.match_type === "semantic"
                    ? `語意${pct}`
                    : "關鍵字";
                const badgeClass =
                  h.match_type === "hybrid"
                    ? "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]"
                    : h.match_type === "semantic"
                    ? "bg-[#D97757]/15 text-[#B8593B] dark:text-[#F0AD93]"
                    : "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)]";
                return (
                  <div
                    key={`${h.source_type ?? "message"}-${h.message_id}`}
                    className="p-2 rounded-xl bg-[var(--wasat-surface-muted)]/60 border border-[var(--wasat-border)] text-[11px]"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-1 mb-1">
                      <span className="text-[var(--wasat-text-muted)] text-[9px]">
                        {h.created_at.slice(0, 16)} · {h.role}
                      </span>
                      <span
                        className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold whitespace-nowrap ${badgeClass}`}
                      >
                        {srcBadge} · {matchLabel}
                      </span>
                    </div>
                    {!isDiary && h.persona_name && (
                      <div className="text-[10px] font-semibold text-[#B8593B] dark:text-[#F0AD93] mb-0.5">
                        · 與 {h.persona_name} 的對話
                      </div>
                    )}
                    <div className="text-[var(--wasat-text)] line-clamp-3">{h.content}</div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {sideTab === "persona" && (
          <div className="space-y-2.5 overflow-y-auto max-h-[calc(100vh-12rem)] pr-1 text-xs">
            <div className="space-y-1.5">
              {personas.map((p) => {
                const packTag = shortPackName(p.avatar_pack_id);
                return (
                  <div
                    key={p.id}
                    className={`p-2.5 rounded-xl border transition-all space-y-1.5 ${
                      p.is_active
                        ? "bg-[var(--wasat-accent-soft)]/70 border-[#D97757]/35"
                        : "bg-[var(--wasat-surface-muted)]/55 border-[var(--wasat-border)]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1.5">
                      <div className="flex items-center gap-1.5 min-w-0">
                        <Sparkles className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
                        <span className="font-bold text-[var(--wasat-text)] truncate">{p.name}</span>
                      </div>
                      {p.is_active ? (
                        <span className="text-[9px] px-1.5 py-0.5 rounded-full bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] font-bold shrink-0">
                          啟用中
                        </span>
                      ) : (
                        <button
                          type="button"
                          disabled={switchingPersona}
                          onClick={() => void onPersonaSwitched(p)}
                          className="text-[10px] px-2 py-0.5 rounded-lg bg-[var(--wasat-surface)] border border-[#D97757]/35 text-[#C46344] dark:text-[#E88D6D] font-bold hover:bg-[var(--wasat-accent-soft)] disabled:opacity-50 shrink-0"
                        >
                          切換
                        </button>
                      )}
                    </div>
                    {packTag && (
                      <div className="text-[10px] text-[var(--wasat-text-muted)] truncate">
                        🎭 外觀：{packTag}
                      </div>
                    )}
                    {p.is_active && (
                      <p className="text-[10px] text-[var(--wasat-text-muted)] line-clamp-3 font-mono leading-relaxed bg-[var(--wasat-surface)]/75 p-2 rounded-lg border border-[var(--wasat-border)]/70">
                        {p.content_md || "尚未設定提示詞內容"}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>

            <button
              type="button"
              onClick={() => setIsModalOpen(true)}
              className="w-full py-2 px-3 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm transition-all"
            >
              <ExternalLink className="w-3.5 h-3.5" />
              <span>展開人設編輯器</span>
            </button>
            <p className="text-[10px] text-[var(--wasat-text-muted)] text-center px-2 leading-relaxed">
              共管理 {personas.length} 位夥伴。切換人格將自動載入其專屬今日對話與相處策略。
            </p>
          </div>
        )}
      </div>

      <PersonaEditorModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        personas={personas}
        onRefresh={onRefresh}
        onPersonaSwitched={onPersonaSwitched}
      />
    </>
  );
};
