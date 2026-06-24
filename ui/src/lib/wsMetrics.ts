import type { SystemMetrics } from "@/types/api";

export type MetricsConnState = "connecting" | "open" | "polling" | "closed";

export interface MetricsClientHandlers {
  onSample: (m: SystemMetrics) => void;
  onState: (s: MetricsConnState) => void;
  /** Called to poll a snapshot when the socket is unavailable. */
  poll: () => Promise<SystemMetrics>;
}

function wsUrl(path: string): string {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${location.host}${path}`;
}

/**
 * Live metrics over WS /ws/metrics with reconnect/backoff and a polling
 * fallback to GET /api/system/metrics when the socket is unavailable.
 */
export class MetricsClient {
  private ws: WebSocket | null = null;
  private pollTimer: ReturnType<typeof setInterval> | null = null;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private attempts = 0;
  private stopped = false;

  constructor(private readonly handlers: MetricsClientHandlers) {}

  start() {
    this.stopped = false;
    this.connect();
  }

  stop() {
    this.stopped = true;
    this.clearTimers();
    if (this.ws) {
      this.ws.onclose = null;
      this.ws.onerror = null;
      this.ws.close();
      this.ws = null;
    }
    this.handlers.onState("closed");
  }

  private clearTimers() {
    if (this.pollTimer) {
      clearInterval(this.pollTimer);
      this.pollTimer = null;
    }
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  private connect() {
    if (this.stopped) return;
    this.handlers.onState("connecting");
    let ws: WebSocket;
    try {
      ws = new WebSocket(wsUrl("/ws/metrics"));
    } catch {
      this.fallbackToPolling();
      return;
    }
    this.ws = ws;

    ws.onopen = () => {
      this.attempts = 0;
      this.stopPolling();
      this.handlers.onState("open");
    };
    ws.onmessage = (ev) => {
      try {
        this.handlers.onSample(JSON.parse(ev.data) as SystemMetrics);
      } catch {
        /* ignore malformed frame */
      }
    };
    ws.onerror = () => {
      // onclose will follow
    };
    ws.onclose = () => {
      this.ws = null;
      if (this.stopped) return;
      this.fallbackToPolling();
      this.scheduleReconnect();
    };
  }

  private scheduleReconnect() {
    if (this.stopped || this.reconnectTimer) return;
    this.attempts += 1;
    const delay = Math.min(1000 * 2 ** this.attempts, 15000);
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect();
    }, delay);
  }

  private fallbackToPolling() {
    if (this.pollTimer || this.stopped) return;
    this.handlers.onState("polling");
    const tick = async () => {
      try {
        const sample = await this.handlers.poll();
        this.handlers.onSample(sample);
      } catch {
        /* keep last data; placeholder handled upstream */
      }
    };
    void tick();
    this.pollTimer = setInterval(tick, 2000);
  }

  private stopPolling() {
    if (this.pollTimer) {
      clearInterval(this.pollTimer);
      this.pollTimer = null;
    }
  }
}
