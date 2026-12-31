import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Circle, Plus } from "lucide-react";
import {
  createOpenLoop,
  deleteOpenLoop,
  listOpenLoops,
  resolveOpenLoop,
  type OpenLoopCreatePayload,
  type OpenLoopItem,
} from "@/api/livingCompanion";
import { OPEN_LOOP_CATEGORY_LABELS, OpenLoopModal } from "./OpenLoopModal";

interface Props {
  onChanged?: () => Promise<void>;
}

export const OpenLoopsSection: React.FC<Props> = ({ onChanged }) => {
  const [items, setItems] = useState<OpenLoopItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [resolvingId, setResolvingId] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedItem, setSelectedItem] = useState<OpenLoopItem | null>(null);

  const loadLoops = useCallback(async () => {
    try { setItems(await listOpenLoops("active")); }
    catch { setItems([]); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void loadLoops(); }, [loadLoops]);

  const showToast = (msg: string) => {
    setFeedback(msg);
    window.setTimeout(() => setFeedback((cur) => (cur === msg ? null : cur)), 2200);
  };

  const handleQuickResolve = async (e: React.MouseEvent, item: OpenLoopItem) => {
    e.stopPropagation();
    if (resolvingId !== null) return;
    setResolvingId(item.id);
    try {
      await resolveOpenLoop(item.id);
      setItems((prev) => prev.filter((x) => x.id !== item.id));
      showToast(`已完結「${item.title}」`);
      if (onChanged) await onChanged();
    } finally { setResolvingId(null); }
  };

  const runMutation = async (fn: () => Promise<unknown>, toast: string) => {
    await fn();
    await loadLoops();
    showToast(toast);
    if (onChanged) await onChanged();
  };

  return (
    <div className="p-2.5 rounded-xl bg-[#FAF6F0] dark:bg-[#26221F] border border-[#E6DCCE] dark:border-[#342F2A] space-y-2">
      <div className="flex items-center justify-between gap-1">
        <span className="text-[11px] font-bold text-[var(--wasat-text)] flex items-center gap-1">
          <span>🫧 近期惦記事項</span>
          <span className="text-[9px] font-semibold px-1.5 py-0.5 rounded-full bg-[#4F8A6E]/[0.12] text-[#4F8A6E] dark:text-[#6EB08F]">全夥伴共用</span>
        </span>
        <button
          type="button"
          onClick={() => { setSelectedItem(null); setModalOpen(true); }}
          className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-lg text-[10px] font-bold text-[#D97757] dark:text-[#E88D6D] hover:bg-[#D97757]/10 transition-colors"
        >
          <Plus className="w-3 h-3" /><span>新增</span>
        </button>
      </div>

      {feedback && (
        <div className="text-[10px] font-semibold text-[#4F8A6E] dark:text-[#6EB08F] px-2 py-1 rounded-lg bg-[#4F8A6E]/10">{feedback}</div>
      )}

      {loading ? (
        <p className="text-[10px] text-[var(--wasat-text-muted)] py-1">載入中...</p>
      ) : items.length === 0 ? (
        <p className="text-[10px] text-[var(--wasat-text-muted)] py-0.5 leading-relaxed">
          目前沒有未完結的惦記事項，聊到重要近況時夥伴會自動記下
        </p>
      ) : (
        <div className="space-y-1.5">
          {items.map((item) => {
            const isResolving = resolvingId === item.id;
            return (
              <div
                key={item.id}
                role="button"
                tabIndex={0}
                onClick={() => { setSelectedItem(item); setModalOpen(true); }}
                onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setSelectedItem(item); setModalOpen(true); } }}
                className={`group flex items-start gap-2 p-2 rounded-xl bg-[#FFFDF9] dark:bg-[#211E1B] border border-[#EAE1D3] dark:border-[#342F2A] hover:border-[#D97757]/55 dark:hover:border-[#E88D6D]/55 cursor-pointer transition-all ${isResolving ? "opacity-40 scale-[0.98]" : ""}`}
              >
                <button
                  type="button"
                  onClick={(e) => void handleQuickResolve(e, item)}
                  disabled={isResolving}
                  title="一鍵標記已完結"
                  className="mt-0.5 shrink-0 text-[var(--wasat-text-muted)] hover:text-[#4F8A6E] dark:hover:text-[#6EB08F] transition-colors"
                >
                  {isResolving ? <CheckCircle2 className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" /> : <Circle className="w-4 h-4" />}
                </button>
                <div className="min-w-0 flex-1 space-y-0.5">
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="text-[11px] font-bold text-[var(--wasat-text)] truncate">{item.title}</span>
                    <span className="text-[9px] font-semibold px-1.5 py-0.5 rounded-full bg-[#D97757]/[0.12] text-[#D97757] dark:text-[#E88D6D] shrink-0">
                      {OPEN_LOOP_CATEGORY_LABELS[item.category] ?? "生活"}
                    </span>
                  </div>
                  {item.context_note && <p className="text-[10px] text-[var(--wasat-text-muted)] line-clamp-2 leading-snug">{item.context_note}</p>}
                  <div className="text-[9px] text-[var(--wasat-text-muted)]/85 flex items-center gap-2 pt-0.5">
                    <span>{item.follow_up_count > 0 ? `已關心 ${item.follow_up_count}/2 次` : "尚待空檔關心"}</span>
                    {item.origin_persona_name && <span className="truncate">· 來自 {item.origin_persona_name}</span>}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <OpenLoopModal
        open={modalOpen}
        item={selectedItem}
        onClose={() => setModalOpen(false)}
        onCreate={(p: OpenLoopCreatePayload) => runMutation(() => createOpenLoop(p), "已記下這件事，之後找空檔關心你")}
        onResolve={(id) => runMutation(() => resolveOpenLoop(id), "已標記為完結")}
        onDelete={(id) => runMutation(() => deleteOpenLoop(id), "已刪除該筆惦記事項")}
      />
    </div>
  );
};
