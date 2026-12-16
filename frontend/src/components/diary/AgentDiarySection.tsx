import React, { useState, useEffect, useCallback } from "react";
import { diaryApi, type DiaryEntryResponse, type DiaryEntryCreate } from "@/api/diary";
import { DiarySidebar } from "@/components/diary/DiarySidebar";
import { DiaryWorkspace } from "@/components/diary/DiaryWorkspace";

export const AgentDiarySection: React.FC = () => {
  const [entries, setEntries] = useState<DiaryEntryResponse[]>([]);
  const [selectedEntry, setSelectedEntry] = useState<DiaryEntryResponse | null>(null);
  const [isNew, setIsNew] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedMonth, setSelectedMonth] = useState(() => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
  });

  const loadEntries = useCallback(async () => {
    try {
      const data = await diaryApi.list({
        month: searchQuery ? undefined : selectedMonth,
        q: searchQuery || undefined,
      });
      setEntries(data);
      if (data.length > 0 && !selectedEntry && !isNew) {
        setSelectedEntry(data[0]);
      } else if (data.length === 0 && !isNew) {
        setSelectedEntry(null);
      }
    } catch {
      // Graceful fallback
    }
  }, [searchQuery, selectedMonth, selectedEntry, isNew]);

  useEffect(() => {
    loadEntries();
  }, [loadEntries]);

  const handleSave = async (payload: DiaryEntryCreate) => {
    if (selectedEntry && !isNew) {
      const updated = await diaryApi.update(selectedEntry.id, payload);
      setSelectedEntry(updated);
    } else {
      const created = await diaryApi.create({ ...payload, source: payload.source ?? "web" });
      setSelectedEntry(created);
      setIsNew(false);
    }
    await loadEntries();
  };

  const handleRequestFeedback = async (id: number) => {
    const updated = await diaryApi.requestFeedback(id);
    setSelectedEntry(updated);
    setEntries((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
  };

  const handleDelete = async (id: number) => {
    await diaryApi.remove(id);
    setSelectedEntry(null);
    setIsNew(false);
    await loadEntries();
  };

  return (
    <div className="flex-1 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 flex overflow-hidden shadow-sm">
      <div className="w-72 shrink-0 h-full">
        <DiarySidebar
          entries={entries}
          selectedId={selectedEntry?.id ?? null}
          onSelect={(e) => {
            setSelectedEntry(e);
            setIsNew(false);
          }}
          onNew={() => {
            setSelectedEntry(null);
            setIsNew(true);
          }}
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          selectedMonth={selectedMonth}
          onMonthChange={setSelectedMonth}
        />
      </div>
      <div className="flex-1 h-full overflow-hidden">
        <DiaryWorkspace
          entry={selectedEntry}
          isNew={isNew}
          onSave={handleSave}
          onDelete={handleDelete}
          onRequestFeedback={handleRequestFeedback}
        />
      </div>
    </div>
  );
};
