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
  onRefresh: () => Promise<void>;
}

export const AgentMemoryPanel: React.FC<Props> = ({
  profileFacts,
  personas,
  onRefresh,
}) => {
  const [sideTab, setSideTab] = useState<"profile" | "dreaming" | "search" | "persona">("profile");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchHits, setSearchHits] = useState<MemorySearchHit[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [isModalOpen, setIsModalOpen] = useState(false);

  const activePersona = personas.find((p) => p.is_active) || personas[0];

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
          <button
            onClick={() => setSideTab("profile")}
            className={`flex-1 py-1 rounded-lg transition-all ${
              sideTab === "profile"
                ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                : "text-[var(--wasat-text-muted)]"
            }`}
          >
            L1 畫像
          </button>
          <button
            onClick={() => setSideTab("dreaming")}
            className={`flex-1 py-1 rounded-lg transition-all ${
              sideTab === "dreaming"
                ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                : "text-[var(--wasat-text-muted)]"
            }`}
          >
            🌙 做夢
          </button>
          <button
            onClick={() => setSideTab("search")}
            className={`flex-1 py-1 rounded-lg transition-all ${
              sideTab === "search"
                ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                : "text-[var(--wasat-text-muted)]"
            }`}
          >
            記憶檢索
          </button>
          <button
            onClick={() => setSideTab("persona")}
            className={`flex-1 py-1 rounded-lg transition-all ${
              sideTab === "persona"
                ? "bg-[var(--wasat-surface)] text-[#D97757] dark:text-[#E88D6D] shadow-sm"
                : "text-[var(--wasat-text-muted)]"
            }`}
          >
            人設
          </button>
        </div>

        {sideTab === "profile" && (
          <div className="space-y-2 overflow-y-auto max-h-[calc(100vh-12rem)] pr-1 text-xs">
            <span className="text-[10px] text-slate-400 font-semibold block">
              行動驗證事實庫 (Action-Verified)
            </span>
            {profileFacts.length === 0 ? (
              <p className="text-[11px] text-slate-400 py-4 text-center">尚無記錄畫像事實。</p>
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

        {sideTab === "dreaming" && <MemoryDreamingPanel onMemoryChanged={onRefresh} />}

        {sideTab === "search" && (
          <div className="space-y-3 flex flex-col h-full text-xs">
            <form onSubmit={handleSearch} className="flex gap-1.5">
              <input
                type="text"
                placeholder="搜尋對話關鍵字（例：拉麵）..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="flex-1 px-2.5 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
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
                    ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300"
                    : h.match_type === "semantic"
                    ? "bg-violet-100 text-violet-700 dark:bg-violet-950/70 dark:text-violet-300"
                    : "bg-slate-200/80 text-slate-600 dark:bg-slate-700 dark:text-slate-300";
                return (
                  <div
                    key={`${h.source_type ?? "message"}-${h.message_id}`}
                    className="p-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 text-[11px]"
                  >
                    <div className="flex items-center justify-between gap-1 mb-1">
                      <span className="text-slate-400 text-[9px]">
                        {h.created_at.slice(0, 16)} · {h.role}
                      </span>
                      <span
                        className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold whitespace-nowrap ${badgeClass}`}
                      >
                        {srcBadge} · {matchLabel}
                      </span>
                    </div>
                    <div className="text-slate-800 dark:text-slate-200 line-clamp-3">{h.content}</div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {sideTab === "persona" && (
          <div className="space-y-3 overflow-y-auto max-h-[calc(100vh-12rem)] pr-1 text-xs">
            <div className="p-3.5 rounded-2xl border bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-700 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5">
                  <Sparkles className="w-4 h-4 text-[#D97757] dark:text-[#E88D6D]" />
                  <span className="font-bold text-slate-800 dark:text-slate-200">
                    {activePersona?.name || "預設人設"}
                  </span>
                </div>
                <span className="text-[9px] px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300 font-bold">
                  啟用中
                </span>
              </div>

              <p className="text-[11px] text-slate-500 dark:text-slate-400 line-clamp-6 font-mono leading-relaxed bg-white/60 dark:bg-slate-900/60 p-2.5 rounded-xl border border-slate-200/60 dark:border-slate-700/60">
                {activePersona?.content_md || "尚未設定提示詞內容"}
              </p>

              <button
                type="button"
                onClick={() => setIsModalOpen(true)}
                className="w-full py-2 px-3 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm transition-all"
              >
                <ExternalLink className="w-3.5 h-3.5" />
                <span>展開人設編輯器</span>
              </button>
            </div>
            <p className="text-[10px] text-slate-400 text-center px-2 leading-relaxed">
              共管理 {personas.length} 組人設預設。點擊展開可享受寬敞視窗與變數快速注入！
            </p>
          </div>
        )}
      </div>

      <PersonaEditorModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        personas={personas}
        onRefresh={onRefresh}
      />
    </>
  );
};
