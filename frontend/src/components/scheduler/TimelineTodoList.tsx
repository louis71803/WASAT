import React, { useState } from "react";
import { Plus, CheckCircle2 } from "lucide-react";
import type { ScheduleItemResponse } from "@/api/scheduler";
import { WarmInteractiveCard } from "@/components/common/WarmInteractiveCard";
import { TodoEditModal } from "@/components/dashboard/TodoEditModal";
import { formatScheduleCategory } from "@/utils/scheduleCategories";

interface Props {
  todos: ScheduleItemResponse[];
  onAddTodo: (title: string) => Promise<void>;
  onToggleTodo: (id: number) => Promise<void>;
  onRefresh?: () => Promise<void>;
}

export const TimelineTodoList: React.FC<Props> = ({
  todos,
  onAddTodo,
  onToggleTodo,
  onRefresh,
}) => {
  const [newTodoTitle, setNewTodoTitle] = useState("");
  const [editingItem, setEditingItem] = useState<ScheduleItemResponse | null>(null);
  const actionableTodos = todos.filter((t) => t.kind === "todo" || t.kind === "reminder");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTodoTitle.trim()) return;
    await onAddTodo(newTodoTitle.trim());
    setNewTodoTitle("");
  };

  return (
    <>
      <WarmInteractiveCard glowTone="sage" padding="md" dataTourId="timeline-todos">
        <div className="space-y-3">
          <h2 className="text-sm font-extrabold text-[var(--wasat-text)] flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-[#4F8A6E] dark:text-[#6EB08F]" />
            <span>待辦清單 (Todos)</span>
          </h2>
          <form onSubmit={handleSubmit} className="flex gap-2">
            <input
              type="text"
              placeholder="新增待辦任務..."
              value={newTodoTitle}
              onChange={(e) => setNewTodoTitle(e.target.value)}
              className="flex-1 px-3 py-1.5 text-xs rounded-xl border border-[#DFD4C4] dark:border-[#3A342E] bg-[var(--wasat-surface-muted)] text-[var(--wasat-text)] focus:outline-none focus:ring-2 focus:ring-[#4F8A6E]/25"
            />
            <button
              type="submit"
              title="新增待辦"
              className="px-2.5 py-1.5 rounded-xl bg-[#4F8A6E] hover:bg-[#41755C] dark:bg-[#6EB08F] dark:hover:bg-[#5E9E7E] text-white shadow-sm transition-colors"
            >
              <Plus className="w-4 h-4" />
            </button>
          </form>
          <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
            {actionableTodos.map((t) => (
              <div
                key={t.id}
                role={onRefresh ? "button" : undefined}
                tabIndex={onRefresh ? 0 : undefined}
                title={onRefresh ? "點擊編輯或刪除此項待辦" : undefined}
                aria-label={onRefresh ? `編輯或刪除待辦「${t.title}」` : undefined}
                onClick={() => {
                  if (onRefresh) setEditingItem(t);
                }}
                onKeyDown={(e) => {
                  if (onRefresh && (e.key === "Enter" || e.key === " ")) {
                    e.preventDefault();
                    setEditingItem(t);
                  }
                }}
                className={`flex items-center justify-between gap-2 p-2.5 rounded-xl bg-[var(--wasat-surface-muted)]/85 border border-[var(--wasat-border)] text-xs transition-colors ${
                  onRefresh
                    ? "cursor-pointer hover:border-[#4F8A6E]/45 hover:bg-[#4F8A6E]/[0.04] focus:outline-none focus:ring-2 focus:ring-[#4F8A6E]/30"
                    : ""
                }`}
              >
                <div className="flex items-center gap-2 min-w-0 flex-1">
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      void onToggleTodo(t.id);
                    }}
                    onKeyDown={(e) => e.stopPropagation()}
                    title="標記已完成"
                    aria-label={`標記「${t.title}」為已完成`}
                    className="p-0.5 text-[var(--wasat-text-muted)] hover:text-[#4F8A6E] dark:hover:text-[#6EB08F] transition-colors shrink-0"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                  </button>
                  <span className="truncate font-medium text-[var(--wasat-text)]">{t.title}</span>
                  {t.synced_providers && t.synced_providers.length > 0 && (
                    <span className="shrink-0 px-1.5 py-0.5 rounded-md text-[10px] font-mono bg-[#4F8A6E]/15 text-[#4F8A6E] dark:bg-[#6EB08F]/15 dark:text-[#6EB08F]">
                      {t.synced_providers.includes("google_tasks")
                        ? "Google Tasks"
                        : t.synced_providers.includes("google_calendar")
                        ? "Google 日曆"
                        : "已同步"}
                    </span>
                  )}
                </div>
                <span className="shrink-0 text-[10px] px-2 py-0.5 rounded-md bg-[var(--wasat-accent-soft)] text-[#D97757] dark:text-[#E88D6D] font-bold">
                  {formatScheduleCategory(t.category)}
                </span>
              </div>
            ))}
          </div>
        </div>
      </WarmInteractiveCard>

      {onRefresh && (
        <TodoEditModal
          item={editingItem}
          onClose={() => setEditingItem(null)}
          onSaved={onRefresh}
        />
      )}
    </>
  );
};
