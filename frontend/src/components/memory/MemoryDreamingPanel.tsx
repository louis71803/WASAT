import React, { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, BookOpen } from "lucide-react";
import type { PersonaResponse } from "@/api/agent";
import {
  consolidationApi,
  type MemoryBriefItem,
  type PersonEntityItem,
  type RelationshipPolicyItem,
} from "@/api/consolidation";
import { getActivePersonaMood, type ActivePersonaMoodResponse } from "@/api/livingCompanion";
import { MemoryEntitiesSection } from "./MemoryEntitiesSection";
import { OpenLoopsSection } from "./OpenLoopsSection";

interface Props {
  activePersona: PersonaResponse | null;
  onMemoryChanged: () => Promise<void>;
  onOpenSettingsWorker?: () => void;
}

export const MemoryDreamingPanel: React.FC<Props> = ({
  activePersona,
  onMemoryChanged,
  onOpenSettingsWorker,
}) => {
  const [latestBrief, setLatestBrief] = useState<MemoryBriefItem | null>(null);
  const [people, setPeople] = useState<PersonEntityItem[]>([]);
  const [policies, setPolicies] = useState<RelationshipPolicyItem[]>([]);
  const [activeMood, setActiveMood] = useState<ActivePersonaMoodResponse | null>(null);

  const activePersonaId = activePersona?.id ?? null;

  const loadAll = useCallback(async () => {
    const [ov, ppl, pols, mood] = await Promise.all([
      consolidationApi.getOverview(activePersonaId),
      consolidationApi.listPeople(),
      consolidationApi.listPolicies(activePersonaId),
      getActivePersonaMood().catch(() => null),
    ]);
    setLatestBrief(ov.latest_brief);
    setPeople(ppl);
    setPolicies(pols);
    setActiveMood(mood);
  }, [activePersonaId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSyncAll = async () => {
    await loadAll();
    await onMemoryChanged();
  };

  const moodSummary = activeMood?.mood_residue?.mood_summary?.trim();
  const lifeSlice = activeMood?.life_slice?.trim();

  return (
    <div className="space-y-3 overflow-y-auto max-h-[calc(100vh-12rem)] pr-1 text-xs">
      {(moodSummary || lifeSlice) && (
        <div
          title={moodSummary || lifeSlice}
          className="px-2.5 py-1.5 rounded-xl bg-[#FAF6F0]/90 dark:bg-[#26221F]/90 border border-[#EAE1D3] dark:border-[#342F2A] text-[10px] text-[var(--wasat-text-muted)] truncate"
        >
          {moodSummary ? `💭 目前餘韻：${moodSummary}` : `☕ 此刻狀態：${lifeSlice}`}
        </div>
      )}

      <div className="p-2.5 rounded-xl bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E6DCCE] dark:border-[#342F2A] space-y-1.5">
        <div className="flex items-center justify-between gap-1">
          <span className="text-[11px] font-bold text-[var(--wasat-text)] flex items-center gap-1">
            <BookOpen className="w-3.5 h-3.5 text-[#4F8A6E] dark:text-[#6EB08F]" />
            近期生活脈絡簡報
            <span className="text-[9px] font-semibold px-1.5 py-0.5 rounded-full bg-[#4F8A6E]/12 text-[#4F8A6E] dark:text-[#6EB08F]">
              全夥伴共用
            </span>
          </span>
          {latestBrief && (
            <span className="text-[9px] text-[var(--wasat-text-muted)]">
              {latestBrief.created_at.slice(0, 10)}
            </span>
          )}
        </div>
        {latestBrief ? (
          <p className="text-[11px] text-[var(--wasat-text-muted)] whitespace-pre-wrap leading-relaxed">
            {latestBrief.brief_md}
          </p>
        ) : (
          <p className="text-[10px] text-[var(--wasat-text-muted)] py-1">
            尚未產生近況簡報，系統會在累積對話與手寫日記後自動整理。
          </p>
        )}
      </div>

      <OpenLoopsSection onChanged={onMemoryChanged} />

      <MemoryEntitiesSection
        activePersona={activePersona}
        people={people}
        policies={policies}
        onChanged={handleSyncAll}
      />

      <div className="pt-2 border-t border-[#EAE1D3] dark:border-[#342F2A] flex items-center justify-between gap-2 text-[10px] text-[var(--wasat-text-muted)]">
        <span className="leading-snug">
          記憶自動整理、備份匯出與安全遺忘已移至「系統設定 → 背景任務」
        </span>
        {onOpenSettingsWorker && (
          <button
            type="button"
            onClick={onOpenSettingsWorker}
            className="shrink-0 inline-flex items-center gap-0.5 font-bold text-[#D97757] dark:text-[#E88D6D] hover:underline whitespace-nowrap"
          >
            <span>前往</span>
            <ArrowUpRight className="w-3 h-3" />
          </button>
        )}
      </div>
    </div>
  );
};
