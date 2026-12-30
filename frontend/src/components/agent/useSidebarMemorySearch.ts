import { useCallback, useEffect, useRef, useState } from "react";
import { agentApi, type MemorySearchHit } from "@/api/agent";

export function useSidebarMemorySearch() {
  const [query, setQuery] = useState("");
  const [searchedQuery, setSearchedQuery] = useState("");
  const [hits, setHits] = useState<MemorySearchHit[]>([]);
  const [searching, setSearching] = useState(false);
  const reqIdRef = useRef(0);
  const debounceRef = useRef<number | null>(null);

  const executeSearch = useCallback(async (raw: string) => {
    const trimmed = raw.trim();
    if (!trimmed) return;
    const reqId = ++reqIdRef.current;
    setSearching(true);
    setSearchedQuery(trimmed);
    try {
      const res = await agentApi.searchMemory(trimmed);
      if (reqId === reqIdRef.current) setHits(res);
    } catch {
      if (reqId === reqIdRef.current) setHits([]);
    } finally {
      if (reqId === reqIdRef.current) setSearching(false);
    }
  }, []);

  const clear = useCallback(() => {
    if (debounceRef.current !== null) {
      window.clearTimeout(debounceRef.current);
      debounceRef.current = null;
    }
    reqIdRef.current += 1;
    setQuery("");
    setSearchedQuery("");
    setHits([]);
    setSearching(false);
  }, []);

  const submitNow = useCallback(() => {
    const trimmed = query.trim();
    if (!trimmed) return;
    if (debounceRef.current !== null) {
      window.clearTimeout(debounceRef.current);
      debounceRef.current = null;
    }
    void executeSearch(trimmed);
  }, [query, executeSearch]);

  useEffect(() => {
    if (debounceRef.current !== null) {
      window.clearTimeout(debounceRef.current);
      debounceRef.current = null;
    }
    const trimmed = query.trim();
    if (!trimmed) {
      reqIdRef.current += 1;
      setSearchedQuery("");
      setHits([]);
      setSearching(false);
      return;
    }
    setSearching(true);
    debounceRef.current = window.setTimeout(() => {
      debounceRef.current = null;
      void executeSearch(trimmed);
    }, 320);
    return () => {
      if (debounceRef.current !== null) {
        window.clearTimeout(debounceRef.current);
        debounceRef.current = null;
      }
    };
  }, [query, executeSearch]);

  return {
    query,
    setQuery,
    searchedQuery: searchedQuery || query.trim(),
    hits,
    searching,
    isActive: Boolean(query.trim()),
    clear,
    submitNow,
  };
}
