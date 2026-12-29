import React, { useEffect, useMemo } from "react";
import { Sparkles } from "lucide-react";
import { WarmSelect, type WarmSelectOption } from "@/components/common/WarmSelect";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface Props {
  value: string;
  onChange: (nextPackId: string) => void;
}

export const PersonaAvatarBindField: React.FC<Props> = ({ value, onChange }) => {
  const catalog = useAvatarStore((s) => s.catalog);
  const catalogLoaded = useAvatarStore((s) => s.catalogLoaded);
  const initAvatarPacks = useAvatarStore((s) => s.initAvatarPacks);

  useEffect(() => {
    if (!catalogLoaded) {
      void initAvatarPacks();
    }
  }, [catalogLoaded, initAvatarPacks]);

  const options = useMemo<WarmSelectOption[]>(() => {
    const list: WarmSelectOption[] = [
      {
        value: "",
        label: "不綁定（維持目前全域頭像）",
        group: "預設模式",
        description: "切換此人格時不更動目前顯示的 2.5D 外觀",
      },
    ];

    const trimmed = value.trim();
    const hasMatch =
      trimmed !== "" && catalog.some((p) => p.id.toLowerCase() === trimmed.toLowerCase());
    if (trimmed !== "" && !hasMatch) {
      const isOfficial = trimmed.toLowerCase().startsWith("official/");
      list.push({
        value: trimmed,
        label: isOfficial
          ? `${trimmed}（尚未下載官方模型，暫以暖光徽章顯示）`
          : `${trimmed}（找不到原模型，已自動降級）`,
        group: isOfficial ? "官方角色（待下載）" : "已失效綁定",
        description: isOfficial
          ? "可執行 tools/download_official_avatars.py 或 scripts/download-official-avatars.bat 一鍵下載"
          : "原 .iki 檔案已移除，可重新選擇或改回不綁定",
      });
    }

    for (const pack of catalog) {
      list.push({
        value: pack.id,
        label: pack.name,
        group: pack.source === "official" ? "官方角色" : "自定義角色",
        description: `${pack.id} · ${pack.expressions.length} 表情 / ${pack.motions.length} 動作`,
      });
    }
    return list;
  }, [catalog, value]);

  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-3">
        <label className="text-xs font-bold text-[var(--wasat-text)] whitespace-nowrap flex items-center gap-1">
          <Sparkles className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
          <span>綁定 2.5D 外觀（選填）：</span>
        </label>
        <div className="flex-1 min-w-[220px] max-w-sm">
          <WarmSelect
            size="sm"
            ariaLabel="綁定 2.5D 角色外觀"
            value={value}
            options={options}
            onChange={onChange}
          />
        </div>
      </div>
      <p className="text-[10px] text-[var(--wasat-text-muted)] pl-0.5 leading-relaxed">
        切換啟用此人格時自動換裝；若於系統設定頁手動預覽其他頭像，重新整理網頁不會被覆蓋。
      </p>
    </div>
  );
};
