import { vi } from "vitest";

type Listener = (ev: any) => void;

/**
 * A controllable fake WebSocket installed on globalThis. Tests drive
 * start/token/done/error events for /ws/chat and metrics samples for
 * /ws/metrics, and can simulate disconnects.
 */
export class MockWebSocket {
  static instances: MockWebSocket[] = [];
  static OPEN = 1;
  static CONNECTING = 0;
  static CLOSED = 3;

  url: string;
  readyState = 0;
  sent: string[] = [];

  onopen: Listener | null = null;
  onmessage: Listener | null = null;
  onerror: Listener | null = null;
  onclose: Listener | null = null;

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.({ type: "close" });
  }

  // --- Test controls -------------------------------------------------------
  open() {
    this.readyState = MockWebSocket.OPEN;
    this.onopen?.({ type: "open" });
  }
  emit(obj: unknown) {
    this.onmessage?.({ data: JSON.stringify(obj) });
  }
  fail() {
    this.onerror?.({ type: "error" });
    this.close();
  }

  static last() {
    return this.instances[this.instances.length - 1];
  }
  static reset() {
    this.instances = [];
  }
}

export function installMockWebSocket() {
  MockWebSocket.reset();
  vi.stubGlobal("WebSocket", MockWebSocket as unknown as typeof WebSocket);
}
