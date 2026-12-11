import React, { useState } from "react";
import { Search, Save } from "lucide-react";
import {
  agentApi,
  type MemorySearchHit,
  type PersonaResponse,
  type ProfileFactResponse,
} from "@/api/agent";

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
  const [sideTab, setSideTab] = useState<"profile" | "search" | "persona">("profile");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchHits, setSearchHits] = useState<MemorySearchHit[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [editingPersona, setEditingPersona] = useState<PersonaResponse | null>(null);
  const [personaMd, setPersonaMd] = useState("");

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

  const handleSavePersona = async (p: PersonaResponse) => {
    await agentApi.updatePersona(p.id, { content_md: personaMd, is_active: true });
    setEditingPersona(null);
    await onRefresh();
  };

  return (
    <div className="w-72 shrink-0 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-3.5 flex flex-col hidden lg:flex space-y-3">
      <div className="flex rounded-xl bg-slate-100 dark:bg-slate-800 p-1 text-[11px] font-bold">
        <button
          onClick={() => setSideTab("profile")}
          className={`flex-1 py-1 rounded-lg transition-all ${
            sideTab === "profile"
              ? "bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm"
              : "text-slate-500"
          }`}
        >
          L1 畫像
        </button>
        <button
          onClick={() => setSideTab("search")}
          className={`flex-1 py-1 rounded-lg transition-all ${
            sideTab === "search"
              ? "bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm"
              : "text-slate-500"
          }`}
        >
          記憶檢索
        </button>
        <button
          onClick={() => setSideTab("persona")}
          className={`flex-1 py-1 rounded-lg transition-all ${
            sideTab === "persona"
              ? "bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm"
              : "text-slate-500"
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
              <div
                key={f.id}
                className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60"
              >
                <div className="flex items-center justify-between text-[10px] text-slate-400 mb-1">
                  <span className="font-bold text-indigo-600 dark:text-indigo-400 uppercase">
                    {f.category}
                  </span>
                  <span>{f.fact_key}</span>
                </div>
                <div className="font-semibold text-slate-800 dark:text-slate-200 text-xs">
                  {f.fact_value}
                </div>
                {f.previous_value && (
                  <div className="text-[10px] text-slate-400 mt-1 line-through">
                    舊值: {f.previous_value}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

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
              className="p-1.5 rounded-xl bg-indigo-600 text-white"
              disabled={searchLoading}
            >
              <Search className="w-3.5 h-3.5" />
            </button>
          </form>
          <div className="flex-1 overflow-y-auto space-y-2 pr-1">
            {searchHits.map((h) => (
              <div
                key={h.message_id}
                className="p-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 text-[11px]"
              >
                <div className="text-slate-400 text-[9px] mb-0.5">
                  {h.created_at.slice(0, 16)} · {h.role}
                </div>
                <div className="text-slate-800 dark:text-slate-200 line-clamp-3">{h.content}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {sideTab === "persona" && (
        <div className="space-y-2 overflow-y-auto max-h-[calc(100vh-12rem)] pr-1 text-xs">
          {personas.map((p) => (
            <div
              key={p.id}
              className="p-3 rounded-xl border bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-700 space-y-2"
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-800 dark:text-slate-200">{p.name}</span>
                <button
                  type="button"
                  onClick={() => {
                    setEditingPersona(p);
                    setPersonaMd(p.content_md);
                  }}
                  className="text-[10px] text-indigo-600 dark:text-indigo-400 font-semibold"
                >
                  編輯
                </button>
              </div>
              {editingPersona?.id === p.id ? (
                <div className="space-y-2">
                  <textarea
                    rows={6}
                    value={personaMd}
                    onChange={(e) => setPersonaMd(e.target.value)}
                    className="w-full p-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 font-mono text-[10px]"
                  />
                  <button
                    type="button"
                    onClick={() => handleSavePersona(p)}
                    className="w-full py-1.5 rounded-lg bg-indigo-600 text-white font-bold text-[11px] flex items-center justify-center gap-1"
                  >
                    <Save className="w-3 h-3" /> 儲存人設
                  </button>
                </div>
              ) : (
                <p className="text-[10px] text-slate-500 dark:text-slate-400 line-clamp-5 font-mono">
                  {p.content_md}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
