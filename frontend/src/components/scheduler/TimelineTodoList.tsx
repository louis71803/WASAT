import React, { useState } from "react";
import { Plus, CheckCircle2 } from "lucide-react";
import type { ScheduleItemResponse } from "@/api/scheduler";

interface Props {
  todos: ScheduleItemResponse[];
  onAddTodo: (title: string) => Promise<void>;
  onToggleTodo: (id: number) => Promise<void>;
}

export const TimelineTodoList: React.FC<Props> = ({ todos, onAddTodo, onToggleTodo }) => {
  const [newTodoTitle, setNewTodoTitle] = useState("");
  const actionableTodos = todos.filter((t) => t.kind === "todo" || t.kind === "reminder");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTodoTitle.trim()) return;
    await onAddTodo(newTodoTitle.trim());
    setNewTodoTitle("");
  };

  return (
    <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-3">
      <h2 className="text-sm font-bold flex items-center gap-2">
        <CheckCircle2 className="w-4 h-4 text-emerald-500" /> 待辦清單 (Todos)
      </h2>
      <form onSubmit={handleSubmit} className="flex gap-2">
        <input
          type="text"
          placeholder="新增待辦任務..."
          value={newTodoTitle}
          onChange={(e) => setNewTodoTitle(e.target.value)}
          className="flex-1 px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800"
        />
        <button type="submit" className="p-1.5 rounded-xl bg-indigo-600 text-white">
          <Plus className="w-4 h-4" />
        </button>
      </form>
      <div className="space-y-2 max-h-52 overflow-y-auto pr-1">
        {actionableTodos.map((t) => (
          <div
            key={t.id}
            className="flex items-center justify-between p-2 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs"
          >
            <div className="flex items-center gap-1.5 truncate pr-2">
              <span className="truncate font-medium">{t.title}</span>
              {t.synced_providers && t.synced_providers.length > 0 && (
                <span className="shrink-0 px-1.5 py-0.2 rounded text-[10px] font-mono bg-sky-100 text-sky-700 dark:bg-sky-950/80 dark:text-sky-300">
                  {t.synced_providers.includes("google_tasks")
                    ? "Google Tasks"
                    : t.synced_providers.includes("google_calendar")
                    ? "Google 日曆"
                    : "已同步"}
                </span>
              )}
            </div>
            <button onClick={() => onToggleTodo(t.id)} className="text-slate-400 hover:text-emerald-500">
              <CheckCircle2 className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};
