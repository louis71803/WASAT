import React, { useState } from "react";
import { Calendar, CalendarCheck2, CheckCircle2, Pencil, Trash2 } from "lucide-react";
import { schedulerApi, type ScheduleItemResponse } from "@/api/scheduler";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { TodoEditModal } from "@/components/dashboard/TodoEditModal";

interface Props {
  items: ScheduleItemResponse[];
  onToggleDone: (id: number) => Promise<void>;
  onChanged: () => Promise<void>;
}

interface FormattedDue {
  label: string;
  isOverdue: boolean;
}

function formatTodoDate(raw: string | null): FormattedDue {
  if (!raw || !raw.trim()) {
    return { label: "無指定日期", isOverdue: false };
  }
  const text = raw.trim();
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const dateOnlyMatch = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text);

  if (dateOnlyMatch) {
    const y = Number(dateOnlyMatch[1]);
    const m = Number(dateOnlyMatch[2]);
    const d = Number(dateOnlyMatch[3]);
    const dt = new Date(y, m - 1, d);
    const label =
      y !== now.getFullYear()
        ? `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`
        : `${String(m).padStart(2, "0")}/${String(d).padStart(2, "0")}`;
    return { label, isOverdue: dt < todayStart };
  }

  const dt = new Date(text);
  if (Number.isNaN(dt.getTime())) {
    return { label: text.slice(0, 16), isOverdue: false };
  }

  const y = dt.getFullYear();
  const mm = String(dt.getMonth() + 1).padStart(2, "0");
  const dd = String(dt.getDate()).padStart(2, "0");
  const hh = String(dt.getHours()).padStart(2, "0");
  const mi = String(dt.getMinutes()).padStart(2, "0");
  const hasTime = !(hh === "00" && mi === "00");
  const datePart = y !== now.getFullYear() ? `${y}-${mm}-${dd}` : `${mm}/${dd}`;
  const label = hasTime ? `${datePart} ${hh}:${mi}` : datePart;
  const isOverdue = hasTime ? dt.getTime() < now.getTime() : dt < todayStart;
  return { label, isOverdue };
}

export const DashboardTodoCard: React.FC<Props> = ({
  items,
  onToggleDone,
  onChanged,
}) => {
  const [editingItem, setEditingItem] = useState<ScheduleItemResponse | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const handleDelete = async (id: number) => {
    setDeletingId(id);
    try {
      await schedulerApi.deleteItem(id);
      setConfirmDeleteId(null);
      await onChanged();
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <>
      <WarmInteractiveCard glowTone="sage" padding="md">
        <div className="space-y-2.5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-extrabold text-[var(--wasat-text)] flex items-center gap-2">
              <CalendarCheck2 className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
              <span>待辦日程清單</span>
            </h2>
            {items.length > 0 && (
              <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-[#4F8A6E]/10 text-[#4F8A6E] dark:bg-[#6EB08F]/15 dark:text-[#6EB08F]">
                {items.length} 項
              </span>
            )}
          </div>

          {items.length === 0 ? (
            <p className="text-xs text-[var(--wasat-text-muted)] py-6 text-center">
              今天目前沒有待處理的排程。
            </p>
          ) : (
            <div className="space-y-2 max-h-[245px] 2xl:max-h-[290px] overflow-y-auto pr-1">
              {items.map((item) => {
                const due = formatTodoDate(item.start_at ?? item.remind_at);
                return (
                  <div
                    key={item.id}
                    className="p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)] transition-colors hover:border-[#4F8A6E]/45 space-y-1"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-2 min-w-0 flex-1">
                        <button
                          type="button"
                          onClick={() => void onToggleDone(item.id)}
                          className="mt-0.5 text-[var(--wasat-text-muted)] hover:text-[#4F8A6E] dark:hover:text-[#6EB08F] transition-colors shrink-0"
                          title="標記為已完成"
                          aria-label={`標記「${item.title}」為已完成`}
                        >
                          <CheckCircle2 className="w-4 h-4" />
                        </button>
                        <span className="text-xs font-semibold leading-snug text-[var(--wasat-text)] line-clamp-2 min-w-0 flex-1">
                          {item.title}
                        </span>
                      </div>

                      {confirmDeleteId === item.id ? (
                        <div className="flex items-center gap-1 shrink-0">
                          <button
                            type="button"
                            disabled={deletingId === item.id}
                            onClick={() => void handleDelete(item.id)}
                            className="px-2 py-0.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-[10px] font-bold"
                          >
                            確認
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteId(null)}
                            className="px-1.5 py-0.5 rounded-lg bg-[var(--wasat-surface)] border border-[var(--wasat-border)] text-[10px]"
                          >
                            取消
                          </button>
                        </div>
                      ) : (
                        <div className="flex items-center gap-0.5 shrink-0">
                          <button
                            type="button"
                            onClick={() => setEditingItem(item)}
                            title="編輯項目"
                            aria-label={`編輯「${item.title}」`}
                            className="p-1 text-[#756B61]/70 dark:text-[#A3988C]/70 hover:text-[#D97757] dark:hover:text-[#E88D6D] transition-colors"
                          >
                            <Pencil className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteId(item.id)}
                            title="刪除項目"
                            aria-label={`刪除「${item.title}」`}
                            className="p-1 text-[#756B61]/70 dark:text-[#A3988C]/70 hover:text-rose-500 transition-colors"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      )}
                    </div>

                    <div className="pl-6 flex items-center justify-between gap-2 flex-wrap">
                      <span
                        className={`flex items-center gap-1 text-xs tabular-nums shrink-0 whitespace-nowrap ${
                          due.isOverdue
                            ? "text-[#C46344] dark:text-[#E88D6D] font-semibold"
                            : "text-[#756B61] dark:text-[#A3988C]"
                        }`}
                      >
                        <Calendar className="w-3 h-3 shrink-0" />
                        <span>{due.isOverdue ? `逾期 · ${due.label}` : due.label}</span>
                      </span>

                      <span className="text-[10px] px-2 py-0.5 rounded-md bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] font-bold shrink-0 whitespace-nowrap">
                        {item.category}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </WarmInteractiveCard>

      <TodoEditModal
        item={editingItem}
        onClose={() => setEditingItem(null)}
        onSaved={onChanged}
      />
    </>
  );
};
