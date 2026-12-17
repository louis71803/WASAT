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
  dismissedNotifyTimestamp: number;
  idlePayload: IdlePayload;
  financePayload: FinancePopupPayload;
  pomodoroPayload: PomodoroPayload;
  notifyPayload: AgentNotifyPayload;
  breakPayload: BreakCompanionPayload;

  setUpdate: (update: ServerStateUpdate) => void;
  setConnected: (connected: boolean) => void;
  setUnreadCount: (count: number) => void;
  tickTtl: () => void;
  dismissNotify: (timestamp?: number) => void;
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

const getInitialDismissedTs = (): number => {
  try {
    const raw = sessionStorage.getItem(NOTIFY_DISMISSED_KEY);
    return raw ? parseInt(raw, 10) || 0 : 0;
  } catch {
    return 0;
  }
};

export const useCubicStore = create<CubicStore>((set, get) => ({
  state: "IDLE",
  ttlSec: 0,
  remainingTtl: 0,
  connected: false,
  unreadCount: 0,
  lastNotifyAt: 0,
  dismissedNotifyTimestamp: getInitialDismissedTs(),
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

  dismissNotify: (timestamp) => {
    const ts = timestamp ?? Date.now();
    try {
      sessionStorage.setItem(NOTIFY_DISMISSED_KEY, String(ts));
    } catch {
      // ignore storage failure
    }
    set({ dismissedNotifyTimestamp: ts });
  },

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
        }
      } else if (s === "FINANCE_POPUP") {
        next.financePayload = { ...prev.financePayload, ...(p as unknown as FinancePopupPayload) };
      } else if (s === "POMODORO") {
        next.pomodoroPayload = { ...prev.pomodoroPayload, ...(p as unknown as PomodoroPayload) };
      } else if (s === "AGENT_NOTIFY") {
        const mergedNotify = { ...prev.notifyPayload, ...(p as unknown as AgentNotifyPayload) };
        next.notifyPayload = mergedNotify;
        next.lastNotifyAt = update.timestamp ? update.timestamp * 1000 : Date.now();
        if (mergedNotify.notification_id) {
          next.unreadCount = prev.unreadCount + 1;
        }
      } else if (s === "BREAK_COMPANION") {
        next.breakPayload = { ...prev.breakPayload, ...(p as unknown as BreakCompanionPayload) };
      }

      return next;
    });
  },

  tickTtl: () => {
    const { remainingTtl, state, lastNotifyAt, dismissNotify } = get();
    if (remainingTtl > 0) {
      const nextTtl = remainingTtl - 1;
      if (nextTtl === 0 && state !== "IDLE" && state !== "POMODORO" && state !== "BREAK_COMPANION") {
        if (state === "AGENT_NOTIFY") {
          dismissNotify(lastNotifyAt || Date.now());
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
