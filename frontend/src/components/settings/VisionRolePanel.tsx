import React, { useState } from "react";
import { BookOpen, CheckCircle2, Trash2, XCircle } from "lucide-react";
import { attachmentsApi } from "@/api/attachments";

interface Props {
  onOpenGuide: () => void;
}

export const VisionRolePanel: React.FC<Props> = ({ onOpenGuide }) => {
  const [cleaning, setCleaning] = useState(false);
  const [result, setResult] = useState<{ text: string; isErr: boolean } | null>(null);

  const handleCleanup = async () => {
    setCleaning(true);
    setResult(null);
    try {
      const res = await attachmentsApi.cleanup();
      const kb = res.freed_bytes > 0 ? `（釋放 ${(res.freed_bytes / 1024).toFixed(0)} KB）` : "";
      setResult({
        text: `已清理 ${res.purged_count} 份過期原檔${kb}`,
        isErr: false,
      });
    } catch (err: unknown) {
      setResult({
        text: `清理失敗：${err instanceof Error ? err.message : String(err)}`,
        isErr: true,
      });
    } finally {
      setCleaning(false);
    }
  };

  return (
    <div className="space-y-2.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-3 px-3.5 py-3 rounded-xl border border-[#E6DCCE] dark:border-[#3A342E] bg-[#FAF6F0]/75 dark:bg-[#211E1B]">
        <p className="text-[11px] text-[var(--wasat-text-muted)] leading-relaxed flex-1 min-w-[220px]">
          支援單輪 10 檔圖片 / PDF、Discord 貼圖與梗圖自動收錄；未釘選原檔滿 30 天自動清理（文字永久保留）
        </p>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            disabled={cleaning}
            onClick={() => void handleCleanup()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[#FFFDF9] dark:bg-[#26221F] hover:bg-[#F5EFE6] dark:hover:bg-[#2E2925] text-[var(--wasat-text)] font-bold text-[11px] disabled:opacity-50 transition-colors"
          >
            <Trash2 className="w-3.5 h-3.5 text-[#D97757] dark:text-[#E88D6D]" />
            <span>{cleaning ? "清理中..." : "立即清理 30 天過期原檔"}</span>
          </button>

          <button
            type="button"
            onClick={onOpenGuide}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-[#D97757]/35 bg-[var(--wasat-accent-soft)]/70 hover:bg-[var(--wasat-accent-soft)] text-[#B8593B] dark:text-[#F0AD93] font-bold text-[11px] transition-colors"
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span>查看視覺手冊</span>
          </button>
        </div>
      </div>

      {result && (
        <div
          className={`px-3 py-2 rounded-xl text-[11px] font-semibold flex items-center gap-2 border ${
            result.isErr
              ? "bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-300"
              : "bg-[#4F8A6E]/[0.12] border-[#4F8A6E]/30 text-[#3D6E56] dark:text-[#86C4A4]"
          }`}
        >
          {result.isErr ? (
            <XCircle className="w-3.5 h-3.5 shrink-0" />
          ) : (
            <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
          )}
          <span>{result.text}</span>
        </div>
      )}
    </div>
  );
};
