import React from "react";
import {
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  Sparkles,
} from "lucide-react";
import type { ConversationDetailResponse, PersonaResponse } from "@/api/agent";
import {
  OldThreadPersonaLockBadge,
  PersonaQuickSwitcher,
} from "@/components/agent/PersonaQuickSwitcher";

interface Props {
  displayName: string;
  activeConv: ConversationDetailResponse | null;
  isStreaming: boolean;
  hasActivePack: boolean;
  chatStageExpanded: boolean;
  onToggleChatStage: () => void;
  leftSidebarOpen: boolean;
  rightSidebarOpen: boolean;
  onToggleLeftSidebar: () => void;
  onToggleRightSidebar: () => void;
  personas: PersonaResponse[];
  activePersona: PersonaResponse | null;
  switchingPersona: boolean;
  onSelectPersona: (persona: PersonaResponse) => Promise<void>;
}

export const AgentChatHeader: React.FC<Props> = ({
  displayName,
  activeConv,
  isStreaming,
  hasActivePack,
  chatStageExpanded,
  onToggleChatStage,
  leftSidebarOpen,
  rightSidebarOpen,
  onToggleLeftSidebar,
  onToggleRightSidebar,
  personas,
  activePersona,
  switchingPersona,
  onSelectPersona,
}) => {
  return (
    <>
      <div className="flex items-center justify-between gap-3 px-4 py-2.5 border-b border-dashed border-[var(--wasat-border)] rounded-t-2xl">
        <div className="flex items-center gap-2.5 min-w-0">
          <button
            type="button"
            onClick={onToggleLeftSidebar}
            title={leftSidebarOpen ? "收合左側對話欄" : "展開左側對話欄"}
            aria-label="收合或展開左側對話欄"
            className="hidden md:inline-flex items-center justify-center w-7 h-7 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:border-[#D97757]/45 transition-colors shrink-0"
          >
            {leftSidebarOpen ? (
              <PanelLeftClose className="w-3.5 h-3.5" />
            ) : (
              <PanelLeftOpen className="w-3.5 h-3.5" />
            )}
          </button>

          {personas.length >= 2 ? (
            <>
              <PersonaQuickSwitcher
                personas={personas}
                activePersona={activePersona}
                disabled={isStreaming || switchingPersona}
                onSelectPersona={onSelectPersona}
              />
              <div className="hidden sm:block min-w-0 text-[11px] text-[var(--wasat-text-muted)] truncate">
                {isStreaming ? "思考與回覆中…" : activeConv?.title || "今日專屬對話"}
              </div>
            </>
          ) : (
            <div className="min-w-0">
              <div className="text-xs font-extrabold text-[var(--wasat-text)] truncate">
                {displayName}
              </div>
              <div className="text-[11px] text-[var(--wasat-text-muted)] truncate">
                {isStreaming
                  ? "思考與回覆中…"
                  : activeConv?.title || "隨時陪伴對話、記帳與排程"}
              </div>
            </div>
          )}
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          {hasActivePack && (
            <button
              type="button"
              onClick={onToggleChatStage}
              title={chatStageExpanded ? "收合夥伴舞台回側欄" : "展開夥伴對話舞台"}
              aria-label={chatStageExpanded ? "收合夥伴舞台回側欄" : "展開夥伴對話舞台"}
              className={`hidden md:inline-flex items-center justify-center w-7 h-7 rounded-lg border transition-colors ${
                chatStageExpanded
                  ? "border-[#D97757]/35 bg-[#D97757]/10 text-[#D97757] dark:text-[#E88D6D]"
                  : "border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D]"
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
            </button>
          )}
          <span
            className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
              isStreaming
                ? "bg-[#D97757]/[0.12] text-[#D97757] dark:text-[#E88D6D] border-[#D97757]/25"
                : "bg-[#4F8A6E]/10 text-[#4F8A6E] dark:text-[#6EB08F] border-[#4F8A6E]/25"
            }`}
          >
            {isStreaming ? "思考中" : "陪伴中"}
          </span>
          <button
            type="button"
            onClick={onToggleRightSidebar}
            title={rightSidebarOpen ? "收合右側記憶欄" : "展開右側記憶欄"}
            aria-label="收合或展開右側記憶欄"
            className="hidden lg:inline-flex items-center justify-center w-7 h-7 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface)]/80 text-[var(--wasat-text-muted)] hover:text-[#D97757] dark:hover:text-[#E88D6D] hover:border-[#D97757]/45 transition-colors shrink-0"
          >
            {rightSidebarOpen ? (
              <PanelRightClose className="w-3.5 h-3.5" />
            ) : (
              <PanelRightOpen className="w-3.5 h-3.5" />
            )}
          </button>
        </div>
      </div>

      <OldThreadPersonaLockBadge activeConv={activeConv} activePersona={activePersona} />
    </>
  );
};
