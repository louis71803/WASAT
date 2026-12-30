import { useCallback, useEffect, useState } from "react";
import { presenceApi, type BreakConfig, type PresenceStatusResponse } from "@/api/presence";

export function fmtDuration(sec: number | null | undefined): string {
  if (sec === null || sec === undefined) return "--";
  const s = Math.max(0, Math.floor(sec));
  const mins = Math.floor(s / 60);
  const rem = s % 60;
  return mins > 0 ? `${mins}分${String(rem).padStart(2, "0")}秒` : `${rem}秒`;
}

export function formatPresenceSource(status: PresenceStatusResponse | null): string {
  if (!status || status.presence_state === "away" || !status.source) return "⚪ 未偵測";
  if (status.source === "host_agent") {
    const os = status.os_type ? status.os_type.charAt(0).toUpperCase() + status.os_type.slice(1) : "Host";
    return `🟢 宿主機在席 (${os})`;
  }
  return "🟡 瀏覽器在席";
}

export function usePresenceLiveStatus() {
  const [status, setStatus] = useState<PresenceStatusResponse | null>(null);
  const [breakDraft, setBreakDraft] = useState<BreakConfig | null>(null);
  const [tickOffsetSec, setTickOffsetSec] = useState(0);

  const loadPresence = useCallback(async (syncForm = false) => {
    try {
      const res = await presenceApi.getStatus();
      setStatus(res);
      setTickOffsetSec(0);
      if (syncForm) setBreakDraft(res.config);
    } catch {
      // ignore transient error
    }
  }, []);

  useEffect(() => {
    void loadPresence(true);
    const poll = window.setInterval(() => {
      if (document.visibilityState === "visible") void loadPresence(false);
    }, 5000);
    return () => clearInterval(poll);
  }, [loadPresence]);

  const canTick = Boolean(
    status &&
      status.presence_state === "active" &&
      status.config.break_engine_enabled &&
      !status.paused_reason &&
      !status.active_break
  );

  useEffect(() => {
    if (!canTick) return;
    const timer = window.setInterval(() => setTickOffsetSec((p) => p + 1), 1000);
    return () => clearInterval(timer);
  }, [canTick]);

  const offset = canTick ? tickOffsetSec : 0;
  const liveSitSec = status ? status.continuous_active_sec + offset : null;
  const liveMicroSec =
    status?.next_micro_in_sec != null ? Math.max(0, status.next_micro_in_sec - offset) : null;

  return {
    presenceStatus: status,
    breakDraft,
    setBreakDraft,
    loadPresence,
    liveSitSec,
    liveMicroSec,
  };
}
