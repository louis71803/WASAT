import React, { useState } from "react";
import {
  agentApi,
  type PersonaResponse,
  type ProfileFactResponse,
} from "@/api/agent";
import { MemoryDreamingPanel } from "@/components/memory/MemoryDreamingPanel";
import { MemorySearchTab } from "@/components/agent/MemorySearchTab";
import { PersonaEditorModal } from "@/components/agent/PersonaEditorModal";
import { PersonaTabList } from "@/components/agent/PersonaTabList";
import { ProfileFactCard } from "@/components/agent/ProfileFactCard";

interface Props {
  profileFacts: ProfileFactResponse[];
  personas: PersonaResponse[];
  switchingPersona?: boolean;
  onRefresh: () => Promise<void>;
  onPersonaSwitched: (
    persona: PersonaResponse,
    options?: { syncAvatar?: boolean; activateIfNeeded?: boolean }
  ) => Promise<void>;
  onJumpToMessage?: (conversationId: number, messageId: number) => void;
  onJumpToDiary?: (diaryId: number) => void;
  onOpenSettingsWorker?: () => void;
}

export const AgentMemoryPanel: React.FC<Props> = ({
  profileFacts,
  personas,
  switchingPersona = false,
  onRefresh,
  onPersonaSwitched,
  onJumpToMessage,
  onJumpToDiary,
  onOpenSettingsWorker,
}) => {
  const [sideTab, setSideTab] = useState<"profile" | "dreaming" | "search" | "persona">("profile");
  const [isModalOpen, setIsModalOpen] = useState(false);

  const activePersona = personas.find((p) => p.is_active) || personas[0] || null;

  const handleUpdateFact = async (factId: number, factValue: string, category?: string) => {
    await agentApi.updateProfileFact(factId, { fact_value: factValue, category });
    await onRefresh();
  };

  const handleDeleteFact = async (factId: number) => {
    await agentApi.deleteProfileFact(factId);
    await onRefresh();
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
              行動驗證事實庫（全夥伴共用 · 點擊編輯）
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
          <MemoryDreamingPanel
            activePersona={activePersona}
            onMemoryChanged={onRefresh}
            onOpenSettingsWorker={onOpenSettingsWorker}
          />
        )}

        {sideTab === "search" && (
          <MemorySearchTab
            onJumpToMessage={onJumpToMessage}
            onJumpToDiary={onJumpToDiary}
          />
        )}

        {sideTab === "persona" && (
          <PersonaTabList
            personas={personas}
            switchingPersona={switchingPersona}
            onSelectPersona={onPersonaSwitched}
            onOpenEditor={() => setIsModalOpen(true)}
          />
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
