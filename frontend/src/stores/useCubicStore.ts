import { create } from "zustand";
import {
  cubicWsClient,
  type CubicState,
  type ServerStateUpdate,
  type IdlePayload,
  type FinancePopupPayload,
  type PomodoroPayload,
  type AgentNotifyPayload,
  type BreakCompanionPayload,
} from "../api/cubicWs";

interface CubicStore {
  state: CubicState;
  ttlSec: number;
  remainingTtl: number;
  connected: boolean;
  unreadCount: number;
  lastNotifyAt: number;
  lastFinanceAt: number;
  dismissedNotifyTimestamp: number;
  activeNotify: AgentNotifyPayload | null;
  notifyKey: string;
  dismissedNotifyKey: string;
  dismissedBreakId: string;
  seenBreakId: string;
  idlePayload: IdlePayload;
  financePayload: FinancePopupPayload;
  pomodoroPayload: PomodoroPayload;
  notifyPayload: AgentNotifyPayload;
  breakPayload: BreakCompanionPayload;

  setUpdate: (update: ServerStateUpdate) => void;
  setConnected: (connected: boolean) => void;
  setUnreadCount: (count: number) => void;
  tickTtl: () => void;
  dismissNotify: (timestamp?: number, key?: string) => void;
  dismissBreakCard: (breakId: string) => void;
  sendKey: (key: "LEFT" | "RIGHT" | "UP" | "DOWN" | "HOME", action?: "SHORT" | "LONG") => void;
}

const defaultIdle: IdlePayload = {
  time_str: "20:24",
  date_str: "12/10 THU",
  mood: "idle",
  next_event: "無即將到來日程",
  unread_count: 0,
};

const defaultFinance: FinancePopupPayload = {
  last_tx: { title: "晚餐拉麵", amount: 280, category: "餐飲", currency: "TWD" },
  today_spent: 430,
  month_budget: 15000,
  month_remaining: 9240,
  top_categories: [
    { name: "餐飲", amount: 3200, pct: 55, color: "#F97316" },
    { name: "交通", amount: 1100, pct: 19, color: "#3B82F6" },
    { name: "娛樂", amount: 900, pct: 16, color: "#A855F7" },
    { name: "其他", amount: 560, pct: 10, color: "#64748B" },
  ],
};

const defaultPomodoro: PomodoroPayload = {
  task_title: "開發 W.A.S.A.T.",
  remaining_sec: 1140,
  total_sec: 1500,
  progress_pct: 24,
  status: "running",
};

const defaultNotify: AgentNotifyPayload = {
  level: "reminder",
  title: "每日記帳提醒",
  message: "今天還沒記錄午餐和晚餐喔，要現在幫你記一筆嗎？",
  avatar_mood: "happy",
};

const defaultBreak: BreakCompanionPayload = {
  break_id: "brk-default",
  notification_id: null,
  break_type: "micro",
  title: "20-20-20 護眼",
  suggestion: "眺望遠方 6 公尺外並喝一口溫水。",
  duration_sec: 20,
  remaining_sec: 20,
  progress_pct: 0,
  avatar_action: "drink_water",
  can_snooze: true,
};

const NOTIFY_DISMISSED_KEY = "wasat_dismissed_notify_ts";
const NOTIFY_DISMISSED_ID_KEY = "wasat_dismissed_notify_key";
let localNotifySeq = 0;

function readSessionValue(key: string): string {
  try {
    return sessionStorage.getItem(key) ?? "";
  } catch {
    return "";
  }
}

export const useCubicStore = create<CubicStore>((set, get) => ({
  state: "IDLE",
  ttlSec: 0,
  remainingTtl: 0,
  connected: false,
  unreadCount: 0,
  lastNotifyAt: 0,
  lastFinanceAt: 0,
  dismissedNotifyTimestamp: parseInt(readSessionValue(NOTIFY_DISMISSED_KEY), 10) || 0,
  activeNotify: null,
  notifyKey: "",
  dismissedNotifyKey: readSessionValue(NOTIFY_DISMISSED_ID_KEY),
  dismissedBreakId: "",
  seenBreakId: "",
  idlePayload: defaultIdle,
  financePayload: defaultFinance,
  pomodoroPayload: defaultPomodoro,
  notifyPayload: defaultNotify,
  breakPayload: defaultBreak,

  setConnected: (connected) => set({ connected }),
  setUnreadCount: (count) =>
    set((prev) => ({
      unreadCount: Math.max(0, count),
      idlePayload: { ...prev.idlePayload, unread_count: Math.max(0, count) },
    })),

  dismissNotify: (timestamp, key) => {
    const ts = timestamp ?? Date.now();
    const resolvedKey = key ?? get().notifyKey;
    try {
      sessionStorage.setItem(NOTIFY_DISMISSED_KEY, String(ts));
      if (resolvedKey) sessionStorage.setItem(NOTIFY_DISMISSED_ID_KEY, resolvedKey);
    } catch {
      // ignore storage failure
    }
    set({
      dismissedNotifyTimestamp: ts,
      dismissedNotifyKey: resolvedKey || get().dismissedNotifyKey,
      activeNotify: null,
    });
  },

  dismissBreakCard: (breakId) => set({ dismissedBreakId: breakId }),

  setUpdate: (update) => {
    const s = update.state;
    const ttl = update.ttl_sec || 0;
    const p = update.payload as Record<string, unknown>;

    set((prev) => {
      const next: Partial<CubicStore> = {
        state: s,
        ttlSec: ttl,
        remainingTtl: ttl,
      };

      if (s === "IDLE") {
        const mergedIdle = { ...prev.idlePayload, ...(p as unknown as IdlePayload) };
        next.idlePayload = mergedIdle;
        if (typeof mergedIdle.unread_count === "number") {
          next.unreadCount = Math.max(0, mergedIdle.unread_count);
          if (mergedIdle.unread_count === 0) {
            next.activeNotify = null;
          }
        }
      } else if (s === "FINANCE_POPUP") {
        next.financePayload = { ...prev.financePayload, ...(p as unknown as FinancePopupPayload) };
        next.lastFinanceAt = Date.now();
      } else if (s === "POMODORO") {
        next.pomodoroPayload = { ...prev.pomodoroPayload, ...(p as unknown as PomodoroPayload) };
      } else if (s === "AGENT_NOTIFY") {
        const mergedNotify = { ...prev.notifyPayload, ...(p as unknown as AgentNotifyPayload) };
        const nid = mergedNotify.notification_id;
        const candidateKey =
          typeof nid === "number" && nid > 0
            ? `nid:${nid}`
            : `ts:${update.timestamp || 0}:${mergedNotify.title}:${++localNotifySeq}`;
        const isDuplicate = candidateKey === prev.notifyKey || candidateKey === prev.dismissedNotifyKey;
        next.notifyPayload = mergedNotify;
        if (!isDuplicate) {
          const nowMs = Math.max(Date.now(), prev.lastNotifyAt + 1);
          next.lastNotifyAt = nowMs;
          next.notifyKey = candidateKey;
          next.activeNotify = mergedNotify;
          if (typeof nid === "number" && nid > 0) {
            next.unreadCount = prev.unreadCount + 1;
          }
        }
      } else if (s === "BREAK_COMPANION") {
        const mergedBreak = { ...prev.breakPayload, ...(p as unknown as BreakCompanionPayload) };
        next.breakPayload = mergedBreak;
        if (mergedBreak.break_id && mergedBreak.break_id !== prev.seenBreakId) {
          next.seenBreakId = mergedBreak.break_id;
          next.lastNotifyAt = Math.max(Date.now(), prev.lastNotifyAt + 1);
          if (typeof mergedBreak.notification_id === "number" && mergedBreak.notification_id > 0) {
            next.unreadCount = prev.unreadCount + 1;
          }
        }
      }

      return next;
    });
  },

  tickTtl: () => {
    const { remainingTtl, state, lastNotifyAt, notifyKey, dismissNotify } = get();
    if (remainingTtl > 0) {
      const nextTtl = remainingTtl - 1;
      if (nextTtl === 0 && state !== "IDLE" && state !== "POMODORO" && state !== "BREAK_COMPANION") {
        if (state === "AGENT_NOTIFY") {
          dismissNotify(lastNotifyAt || Date.now(), notifyKey);
        }
        set({ state: "IDLE", remainingTtl: 0, ttlSec: 0 });
      } else {
        set({ remainingTtl: nextTtl });
      }
    }
  },

  sendKey: (key, action = "SHORT") => {
    cubicWsClient.sendKey(key, action);
  },
}));
