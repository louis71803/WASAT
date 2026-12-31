import React, { useMemo } from "react";
import type { ConversationDetailResponse, PersonaResponse } from "@/api/agent";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";

interface Props {
  personas: PersonaResponse[];
  activePersona: PersonaResponse | null;
  disabled?: boolean;
  onSelectPersona: (persona: PersonaResponse) => Promise<void>;
}

export const PersonaQuickSwitcher: React.FC<Props> = ({
  personas,
  activePersona,
  disabled = false,
  onSelectPersona,
}) => {
  const options = useMemo<WarmSelectOption[]>(
    () =>
      personas.map((p) => ({
        value: String(p.id),
        label: p.name,
        description: p.avatar_pack_id ? `外觀：${p.avatar_pack_id}` : undefined,
      })),
    [personas]
  );

  if (personas.length < 2 || !activePersona) return null;

  return (
    <div className="w-36 sm:w-44 shrink-0">
      <WarmSelect
        size="sm"
        ariaLabel="快速切換夥伴人格"
        value={String(activePersona.id)}
        options={options}
        disabled={disabled}
        searchable={false}
        onChange={(val) => {
          const target = personas.find((p) => String(p.id) === val);
          if (target && target.id !== activePersona.id) {
            void onSelectPersona(target);
          }
        }}
      />
    </div>
  );
};

interface LockBadgeProps {
  activeConv: ConversationDetailResponse | null;
  activePersona: PersonaResponse | null;
}

export const OldThreadPersonaLockBadge: React.FC<LockBadgeProps> = ({
  activeConv,
  activePersona,
}) => {
  if (
    !activeConv ||
    typeof activeConv.persona_id !== "number" ||
    !activePersona ||
    activeConv.persona_id === activePersona.id
  ) {
    return null;
  }

  return (
    <div className="px-4 py-1.5 border-b border-dashed border-[#D97757]/30 bg-[#D97757]/10 dark:bg-[#E88D6D]/[0.12] text-[11px] font-semibold text-[#A84F33] dark:text-[#F0AD93] flex items-center justify-between gap-2">
      <span className="truncate">
        續聊模式 · 此對話將以「{activeConv.persona_name ?? "原人格"}」口吻回覆
      </span>
    </div>
  );
};
