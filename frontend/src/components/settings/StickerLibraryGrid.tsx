import React, { useRef, useState } from "react";
import type { StickerAssetItem } from "@/api/stickers";
import { SettingsAccordionItem } from "@/components/settings/SettingsAccordionItem";
import { FolderOpen, Plus, X } from "lucide-react";

interface StickerLibraryGridProps {
  stickers: StickerAssetItem[];
  uploading: boolean;
  onUploadFile: (file: File) => void;
  onDeleteSticker: (id: number) => void;
}

export const StickerLibraryGrid: React.FC<StickerLibraryGridProps> = ({
  stickers,
  uploading,
  onUploadFile,
  onDeleteSticker,
}) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (file) onUploadFile(file);
  };

  return (
    <SettingsAccordionItem
      compact
      title="我的梗圖庫"
      badge={`${stickers.length} 張`}
      badgeTone={stickers.length > 0 ? "accent" : "muted"}
    >
      <div className="space-y-2.5">
        <div className="flex justify-end">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/webp,image/png,image/jpeg,image/gif"
            className="hidden"
            onChange={handleFileChange}
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="px-3 py-1 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:bg-[var(--wasat-surface-muted)] text-[11px] font-bold flex items-center gap-1 disabled:opacity-50 transition-colors"
          >
            <Plus className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <span>{uploading ? "上傳中…" : "上傳梗圖"}</span>
          </button>
        </div>

        {stickers.length > 0 ? (
          <div className="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-8 gap-2">
            {stickers.map((item) => (
              <div
                key={item.id}
                className="group relative aspect-square rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] overflow-hidden flex items-center justify-center p-1"
                title={`${item.filename}${item.tags.length ? ` · ${item.tags.join(", ")}` : ""}`}
              >
                <img
                  src={item.url}
                  alt={item.filename}
                  loading="lazy"
                  className="max-w-full max-h-full object-contain rounded-lg"
                />
                {confirmDeleteId === item.id ? (
                  <div className="absolute inset-0 bg-black/70 flex flex-col items-center justify-center gap-1 p-1 text-[10px]">
                    <button
                      type="button"
                      onClick={() => {
                        onDeleteSticker(item.id);
                        setConfirmDeleteId(null);
                      }}
                      className="px-2 py-0.5 rounded bg-rose-500 text-white font-bold"
                    >
                      刪除
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(null)}
                      className="px-2 py-0.5 rounded bg-white/20 text-white"
                    >
                      取消
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setConfirmDeleteId(item.id)}
                    title="移除此貼圖"
                    className="opacity-0 group-hover:opacity-100 transition-opacity absolute top-1 right-1 w-5 h-5 rounded-full bg-black/60 text-white flex items-center justify-center hover:bg-rose-500"
                  >
                    <X className="w-3 h-3" />
                  </button>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div className="p-3 rounded-xl border border-dashed border-[var(--wasat-border)] text-center text-[11px] text-[var(--wasat-text-muted)]">
            目前尚未收錄任何貼圖或梗圖；聊天直接傳梗圖就會自動收集，或點上方按鈕立即上傳。
          </div>
        )}

        <p className="text-[11px] text-[var(--wasat-text-muted)] flex items-center gap-1.5">
          <FolderOpen className="w-3.5 h-3.5 shrink-0 text-[#D97757] dark:text-[#E88D6D]" />
          <span>
            也可將個人貼圖放入{" "}
            <code className="font-mono text-[10px] px-1 py-0.5 rounded bg-[var(--wasat-surface)] border border-[var(--wasat-border)]">
              frontend/public/assets/stickers/custom/
            </code>{" "}
            自動偵測
          </span>
        </p>
      </div>
    </SettingsAccordionItem>
  );
};
