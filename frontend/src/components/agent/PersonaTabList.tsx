import React from "react";
import { ExternalLink, Sparkles } from "lucide-react";
import type { PersonaResponse } from "@/api/agent";

interface Props {
  personas: PersonaResponse[];
  switchingPersona?: boolean;
  onSelectPersona: (persona: PersonaResponse) => Promise<void>;
  onOpenEditor: () => void;
}

export const PersonaTabList: React.FC<Props> = ({
  personas,
  switchingPersona = false,
  onSelectPersona,
  onOpenEditor,
}) => (
  <div className="space-y-2.5 overflow-y-auto max-h-[calc(100vh-12rem)] pr-1 text-xs">
    <div className="space-y-1.5">
      {personas.map((p) => (
        <button
          key={p.id}
          type="button"
          disabled={switchingPersona}
          onClick={() => {
            if (!p.is_active) void onSelectPersona(p);
          }}
          className={`w-full text-left px-3 py-2.5 rounded-xl border transition-all flex items-center justify-between gap-2 disabled:opacity-60 ${
            p.is_active
              ? "bg-[var(--wasat-accent-soft)]/75 border-[#D97757]/40 cursor-default"
              : "bg-[#FAF6F0] dark:bg-[#26221F] border-[#E6DCCE] dark:border-[#342F2A] hover:border-[#D97757]/55 hover:bg-[var(--wasat-accent-soft)]/35 cursor-pointer"
          }`}
        >
          <div className="flex items-center gap-2 min-w-0">
            <Sparkles className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D] shrink-0" />
            <span className="font-bold text-[var(--wasat-text)] truncate">{p.name}</span>
          </div>
          {p.is_active && (
            <span className="text-[9px] px-1.5 py-0.5 rounded-full bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] font-bold shrink-0">
              啟用中
            </span>
          )}
        </button>
      ))}
    </div>

    <button
      type="button"
      onClick={onOpenEditor}
      className="w-full py-2 px-3 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] dark:hover:bg-[#F09D80] text-white font-bold text-xs flex items-center justify-center gap-1.5 shadow-sm transition-all"
    >
      <ExternalLink className="w-3.5 h-3.5" />
      <span>展開人設編輯器</span>
    </button>
    <p className="text-[10px] text-[var(--wasat-text-muted)] text-center px-2 leading-relaxed">
      共管理 {personas.length} 位夥伴。點擊夥伴卡即可切換其專屬對話與相處策略。
    </p>
  </div>
);
