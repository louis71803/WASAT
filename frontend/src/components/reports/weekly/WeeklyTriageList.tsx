import React, { useState } from "react";
import { CalendarClock, Check, CheckCheck, Pencil, Sparkles, Trash2 } from "lucide-react";
import type {
  TriageActionType,
  WeeklyTriageActionItem,
  WeeklyTriageProposal,
} from "@/api/weeklyReview";
import { WarmDatePicker } from "@/components/common/WarmDatePicker";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";

const ACTION_BADGE: Record<TriageActionType, { label: string; cls: string }> = {
  complete: { label: "建議標記完成", cls: "bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F]" },
  update: { label: "建議修正拆分", cls: "bg-[#D97757]/15 text-[#C46344] dark:text-[#E88D6D]" },
  postpone: { label: "建議順延下週", cls: "bg-[#D4954A]/18 text-[#A46B22] dark:text-[#E5AD61]" },
  delete: { label: "建議刪除作廢", cls: "bg-rose-500/15 text-rose-700 dark:text-rose-300" },
  keep: { label: "維持原樣", cls: "bg-[var(--wasat-surface-muted)] text-[var(--wasat-text-muted)]" },
};

const APPLIED_LABEL: Record<TriageActionType, string> = {
  complete: "✅ 已標記完成並核銷提醒",
  update: "✏️ 已套用修正",
  postpone: "📅 已順延至下週（提醒已重設）",
  delete: "🗑️ 已刪除並清除通知紅點",
  keep: "保留不動",
};

interface WeeklyTriageListProps {
  proposals: WeeklyTriageProposal[];
  busy: boolean;
  onApply: (actions: WeeklyTriageActionItem[]) => Promise<void>;
}

export const WeeklyTriageList: React.FC<WeeklyTriageListProps> = ({
  proposals,
  busy,
  onApply,
}) => {
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editDesc, setEditDesc] = useState("");
  const [postponeDates, setPostponeDates] = useState<Record<number, string>>({});

  const pendingProposals = proposals.filter((p) => !p.applied_action);

  const handleBatchApplyAll = async () => {
    const batch: WeeklyTriageActionItem[] = pendingProposals
      .filter((p) => p.suggested_action !== "keep")
      .map((p) => ({
        schedule_id: p.schedule_id,
        action: p.suggested_action,
        title: p.suggested_title ?? undefined,
        description: p.suggested_description ?? undefined,
        postpone_date: postponeDates[p.schedule_id] || p.suggested_date || undefined,
      }));
    if (batch.length > 0) await onApply(batch);
  };

  return (
    <WarmInteractiveCard glowTone={pendingProposals.length > 0 ? "terracotta" : "sage"} padding="md">
      <div className="space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-extrabold text-[var(--wasat-text)]">
              ① 🧹 待辦大掃除（過期／停滯任務拍板）
            </h2>
            <p className="text-[11px] text-[var(--wasat-text-muted)] mt-0.5">
              拍板後即時同步 Google Tasks／日曆，並自動核銷舊過期通知紅點。
            </p>
          </div>
          {pendingProposals.some((p) => p.suggested_action !== "keep") && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleBatchApplyAll()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#D97757] hover:bg-[#C46344] dark:bg-[#E88D6D] text-white font-bold shadow-sm disabled:opacity-50"
            >
              <CheckCheck className="w-3.5 h-3.5" />
              <span>一鍵套用所有建議 ({pendingProposals.length})</span>
            </button>
          )}
        </div>

        {proposals.length === 0 ? (
          <div className="p-5 rounded-2xl border border-dashed border-[#4F8A6E]/35 bg-[#4F8A6E]/[0.06] text-center space-y-1.5">
            <Sparkles className="w-6 h-6 text-[#4F8A6E] dark:text-[#6EB08F] mx-auto" />
            <p className="font-extrabold text-[#4F8A6E] dark:text-[#6EB08F]">
              太清爽了！本週沒有任何過期或停滯的待辦事項 ✨
            </p>
            <p className="text-[11px] text-[var(--wasat-text-muted)]">
              直接往下看看本週的成長精粹與下週行程即可。
            </p>
          </div>
        ) : (
          <div className="space-y-2.5">
            {proposals.map((p) => {
              const badge = ACTION_BADGE[p.suggested_action] ?? ACTION_BADGE.keep;
              const isEditing = editingId === p.schedule_id;
              const chosenDate = postponeDates[p.schedule_id] ?? p.suggested_date ?? "";

              return (
                <div
                  key={p.schedule_id}
                  className={`p-3 rounded-xl border transition-colors space-y-2 ${
                    p.applied_action
                      ? "border-[#4F8A6E]/35 bg-[#4F8A6E]/[0.06] opacity-80"
                      : "border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/85 hover:border-[#D97757]/50"
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-1 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="font-extrabold text-[var(--wasat-text)]">{p.title}</span>
                        <span className="px-1.5 py-0.5 rounded bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[10px] font-mono text-[var(--wasat-text-muted)]">
                          停滯 {p.overdue_days} 天
                        </span>
                        <span className={`px-2 py-0.5 rounded-md text-[10px] font-bold ${badge.cls}`}>
                          {badge.label}
                        </span>
                      </div>
                      {p.reason && (
                        <p className="text-[11px] text-[var(--wasat-text-muted)]">💡 {p.reason}</p>
                      )}
                      {p.suggested_title && p.suggested_title !== p.title && !isEditing && (
                        <p className="text-[11px] font-semibold text-[#C46344] dark:text-[#E88D6D]">
                          建議修正標題：「{p.suggested_title}」
                        </p>
                      )}
                    </div>

                    {p.applied_action ? (
                      <span className="px-2.5 py-1 rounded-xl bg-[#4F8A6E]/15 text-[#4F8A6E] dark:text-[#6EB08F] text-[11px] font-bold shrink-0">
                        {APPLIED_LABEL[p.applied_action]}
                      </span>
                    ) : (
                      <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void onApply([{ schedule_id: p.schedule_id, action: "complete" }])}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl bg-[#4F8A6E]/15 hover:bg-[#4F8A6E]/25 text-[#4F8A6E] dark:text-[#6EB08F] font-bold"
                        >
                          <Check className="w-3 h-3" />
                          <span>完成</span>
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => {
                            if (isEditing) {
                              setEditingId(null);
                            } else {
                              setEditingId(p.schedule_id);
                              setEditTitle(p.suggested_title || p.title);
                              setEditDesc(p.suggested_description ?? p.description);
                            }
                          }}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl border border-[var(--wasat-border)] bg-[var(--wasat-surface)] hover:border-[#D97757] text-[var(--wasat-text)] font-bold"
                        >
                          <Pencil className="w-3 h-3 text-[#D97757]" />
                          <span>修正</span>
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            void onApply([
                              {
                                schedule_id: p.schedule_id,
                                action: "postpone",
                                postpone_date: chosenDate || undefined,
                              },
                            ])
                          }
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-xl bg-[#D4954A]/15 hover:bg-[#D4954A]/25 text-[#A46B22] dark:text-[#E5AD61] font-bold"
                        >
                          <CalendarClock className="w-3 h-3" />
                          <span>順延{chosenDate ? ` (${chosenDate.slice(5)})` : "下週"}</span>
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void onApply([{ schedule_id: p.schedule_id, action: "delete" }])}
                          className="p-1.5 rounded-xl border border-[var(--wasat-border)] hover:border-rose-400 text-[var(--wasat-text-muted)] hover:text-rose-600"
                          title="刪除作廢"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    )}
                  </div>

                  {!p.applied_action && (
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <span className="text-[10px] text-[var(--wasat-text-muted)]">自訂順延日：</span>
                      <WarmDatePicker
                        value={chosenDate}
                        onChange={(ymd) => setPostponeDates((prev) => ({ ...prev, [p.schedule_id]: ymd }))}
                        placeholder="預設 +7 天"
                        className="w-36"
                      />
                    </div>
                  )}

                  {isEditing && !p.applied_action && (
                    <div className="p-2.5 rounded-xl bg-[var(--wasat-surface)] border border-dashed border-[#D97757]/40 space-y-2">
                      <input
                        type="text"
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        placeholder="修正後標題（例如僅保留未完成部分）"
                        className="w-full px-2.5 py-1.5 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)]"
                      />
                      <input
                        type="text"
                        value={editDesc}
                        onChange={(e) => setEditDesc(e.target.value)}
                        placeholder="備註說明（選填）"
                        className="w-full px-2.5 py-1.5 rounded-lg border border-[var(--wasat-border)] bg-[var(--wasat-surface-muted)]/35 text-[var(--wasat-text)]"
                      />
                      <div className="flex justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="px-2.5 py-1 rounded-lg border border-[var(--wasat-border)] text-[var(--wasat-text-muted)]"
                        >
                          取消
                        </button>
                        <button
                          type="button"
                          disabled={busy || !editTitle.trim()}
                          onClick={async () => {
                            await onApply([
                              {
                                schedule_id: p.schedule_id,
                                action: "update",
                                title: editTitle.trim(),
                                description: editDesc.trim(),
                              },
                            ]);
                            setEditingId(null);
                          }}
                          className="px-3 py-1 rounded-lg bg-[#D97757] text-white font-bold"
                        >
                          套用修正
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </WarmInteractiveCard>
  );
};
