export type CubicState =
  | "IDLE"
  | "FINANCE_POPUP"
  | "POMODORO"
  | "AGENT_NOTIFY"
  | "BREAK_COMPANION";

export interface IdlePayload {
  time_str: string;
  date_str: string;
  mood: "idle" | "sleepy" | "happy" | "focus" | "music";
  next_event: string;
  unread_count: number;
}

export interface TopCategoryItem {
  name: string;
  amount: number;
  pct: number;
  color: string;
}

export interface LastTransactionItem {
  title: string;
  amount: number;
  category: string;
  currency: string;
}

export interface FinancePopupPayload {
  last_tx: LastTransactionItem;
  today_spent: number;
  month_budget: number;
  month_remaining: number;
  top_categories: TopCategoryItem[];
}

export interface PomodoroPayload {
  task_title: string;
  remaining_sec: number;
  total_sec: number;
  progress_pct: number;
  status: string;
}

export interface AgentNotifyPayload {
  notification_id?: number | null;
  level: string;
  title: string;
  message: string;
  avatar_mood: string;
}

export interface BreakCompanionPayload {
  break_id: string;
  notification_id?: number | null;
  break_type: "micro" | "long";
  title: string;
  suggestion: string;
  duration_sec: number;
  remaining_sec: number;
  progress_pct: number;
  avatar_action: "drink_water" | "look_far" | "stretch" | "breathe";
  can_snooze: boolean;
}

export type CubicPayload =
  | IdlePayload
  | FinancePopupPayload
  | PomodoroPayload
  | AgentNotifyPayload
  | BreakCompanionPayload;

export interface ServerStateUpdate {
  type: "state_update";
  state: CubicState;
  ttl_sec: number;
  timestamp: number;
  payload: Record<string, unknown>;
}

export interface ServerPong {
  type: "pong";
  timestamp: number;
}

export class CubicWebSocketClient {
  private ws: WebSocket | null = null;
  private reconnectTimer: number | null = null;
  private pingTimer: number | null = null;
  private reconnectDelay = 1000;
  private maxReconnectDelay = 15000;
  private onStateUpdateCb: ((update: ServerStateUpdate) => void) | null = null;
  private onConnectionChangeCb: ((connected: boolean) => void) | null = null;

  connect(
    onStateUpdate: (update: ServerStateUpdate) => void,
    onConnectionChange?: (connected: boolean) => void
  ): void {
    this.onStateUpdateCb = onStateUpdate;
    this.onConnectionChangeCb = onConnectionChange || null;
    this.initSocket();
  }

  private initSocket(): void {
    if (this.ws) {
      try {
        this.ws.close();
      } catch {
        // ignore
      }
    }

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${protocol}//${window.location.host}/ws/cubic`;

    try {
      this.ws = new WebSocket(url);
    } catch (e) {
      console.error("[CubicWS] Connection failed to open:", e);
      this.scheduleReconnect();
      return;
    }

    this.ws.onopen = () => {
      this.reconnectDelay = 1000;
      this.onConnectionChangeCb?.(true);
      this.sendHello();
      this.startPing();
    };

    this.ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "state_update") {
          this.onStateUpdateCb?.(msg as ServerStateUpdate);
        }
      } catch (err) {
        console.error("[CubicWS] Failed to parse message:", err, event.data);
      }
    };

    this.ws.onclose = () => {
      this.cleanup();
      this.onConnectionChangeCb?.(false);
      this.scheduleReconnect();
    };

    this.ws.onerror = () => {
      // triggers onclose
    };
  }

  private sendHello(): void {
    this.send({
      type: "hello",
      client_type: "virtual_web",
      device_id: "web-sim-01",
      capabilities: ["display", "keys"],
    });
  }

  private startPing(): void {
    this.stopPing();
    this.pingTimer = window.setInterval(() => {
      this.send({ type: "ping" });
    }, 30000);
  }

  private stopPing(): void {
    if (this.pingTimer !== null) {
      clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
  }

  sendKey(key: "LEFT" | "RIGHT" | "UP" | "DOWN" | "HOME", action: "SHORT" | "LONG" = "SHORT"): void {
    this.send({
      type: "key_event",
      key,
      action,
    });
  }

  private send(obj: unknown): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(obj));
    }
  }

  private scheduleReconnect(): void {
    if (this.reconnectTimer !== null) return;
    this.reconnectTimer = window.setTimeout(() => {
      this.reconnectTimer = null;
      this.reconnectDelay = Math.min(this.reconnectDelay * 2, this.maxReconnectDelay);
      this.initSocket();
    }, this.reconnectDelay);
  }

  private cleanup(): void {
    this.stopPing();
    if (this.ws) {
      this.ws.onopen = null;
      this.ws.onmessage = null;
      this.ws.onclose = null;
      this.ws.onerror = null;
      this.ws = null;
    }
  }

  disconnect(): void {
    if (this.reconnectTimer !== null) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.cleanup();
    this.onConnectionChangeCb?.(false);
  }
}

export const cubicWsClient = new CubicWebSocketClient();
