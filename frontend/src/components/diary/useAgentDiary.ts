import { useCallback, useEffect, useState } from "react";
import { diaryApi, type DiaryEntryCreate, type DiaryEntryResponse } from "@/api/diary";

export function useAgentDiary(enabled: boolean) {
  const [entries, setEntries] = useState<DiaryEntryResponse[]>([]);
  const [selectedEntry, setSelectedEntry] = useState<DiaryEntryResponse | null>(null);
  const [isNew, setIsNew] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedMonth, setSelectedMonth] = useState(() => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
  });

  const loadEntries = useCallback(async () => {
    if (!enabled) return;
    try {
      const data = await diaryApi.list({
        month: searchQuery.trim() ? undefined : selectedMonth || undefined,
        q: searchQuery.trim() || undefined,
      });
      setEntries(data);
      setSelectedEntry((prev) => {
        if (isNew) return prev;
        if (prev) {
          const match = data.find((d) => d.id === prev.id);
          return match ?? prev;
        }
        return data[0] ?? null;
      });
    } catch {
      // Graceful fallback
    }
  }, [enabled, searchQuery, selectedMonth, isNew]);

  useEffect(() => {
    void loadEntries();
  }, [loadEntries]);

  const selectEntry = useCallback((entry: DiaryEntryResponse | null) => {
    setSelectedEntry(entry);
    setIsNew(false);
  }, []);

  const startNewEntry = useCallback(() => {
    setSelectedEntry(null);
    setIsNew(true);
  }, []);

  const openDiaryById = useCallback(async (diaryId: number) => {
    try {
      const entry = await diaryApi.get(diaryId);
      setIsNew(false);
      setSelectedEntry(entry);
      if (entry.entry_date.length >= 7) {
        setSelectedMonth(entry.entry_date.slice(0, 7));
      }
      setSearchQuery("");
    } catch {
      // Ignore if deleted
    }
  }, []);

  const handleSave = useCallback(
    async (payload: DiaryEntryCreate) => {
      if (selectedEntry && !isNew) {
        const updated = await diaryApi.update(selectedEntry.id, payload);
        setSelectedEntry(updated);
      } else {
        const created = await diaryApi.create({ ...payload, source: payload.source ?? "web" });
        setSelectedEntry(created);
        setIsNew(false);
      }
      await loadEntries();
    },
    [selectedEntry, isNew, loadEntries]
  );

  const handleRequestFeedback = useCallback(async (id: number) => {
    const updated = await diaryApi.requestFeedback(id);
    setSelectedEntry(updated);
    setEntries((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
  }, []);

  const handleDelete = useCallback(
    async (id: number) => {
      await diaryApi.remove(id);
      setSelectedEntry(null);
      setIsNew(false);
      await loadEntries();
    },
    [loadEntries]
  );

  return {
    entries,
    selectedEntry,
    isNew,
    searchQuery,
    selectedMonth,
    setSearchQuery,
    setSelectedMonth,
    selectEntry,
    startNewEntry,
    openDiaryById,
    handleSave,
    handleRequestFeedback,
    handleDelete,
  };
}
