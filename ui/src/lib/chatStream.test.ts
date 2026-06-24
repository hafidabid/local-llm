import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { streamChat } from "./chatStream";
import { installMockWebSocket, MockWebSocket } from "@/test/mockWebSocket";

const body = {
  messages: [{ role: "user" as const, content: "hi" }],
  temperature: 0.7,
};

describe("streamChat (WS primary)", () => {
  beforeEach(() => {
    installMockWebSocket();
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("emits start, appends tokens in order, captures usage on done", () => {
    const tokens: string[] = [];
    let usage: unknown = null;
    let started = false;

    streamChat(body, {
      onStart: () => (started = true),
      onToken: (t) => tokens.push(t),
      onDone: ({ usage: u }) => (usage = u),
      onError: () => {},
    });

    const ws = MockWebSocket.last();
    ws.open();
    expect(JSON.parse(ws.sent[0]).messages[0].content).toBe("hi");

    ws.emit({ type: "start", model: "m", temperature: 0.7 });
    ws.emit({ type: "token", text: "Hel" });
    ws.emit({ type: "token", text: "lo" });
    ws.emit({
      type: "done",
      latency_seconds: 1,
      usage: { prompt_tokens: 2, completion_tokens: 2, total_tokens: 4, tokens_per_second: 5, latency_seconds: 1 },
    });

    expect(started).toBe(true);
    expect(tokens.join("")).toBe("Hello");
    expect(usage).toMatchObject({ completion_tokens: 2, tokens_per_second: 5 });
  });

  it("surfaces error events", () => {
    const onError = vi.fn();
    streamChat(body, { onToken: () => {}, onDone: () => {}, onError });
    const ws = MockWebSocket.last();
    ws.open();
    ws.emit({ type: "error", message: "model unavailable" });
    expect(onError).toHaveBeenCalledWith("model unavailable");
  });

  it("keeps partial output and signals disconnect on mid-stream close", () => {
    const onDisconnect = vi.fn();
    const tokens: string[] = [];
    streamChat(body, {
      onToken: (t) => tokens.push(t),
      onDone: () => {},
      onError: () => {},
      onDisconnect,
    });
    const ws = MockWebSocket.last();
    ws.open();
    ws.emit({ type: "token", text: "partial" });
    ws.close();
    expect(tokens.join("")).toBe("partial");
    expect(onDisconnect).toHaveBeenCalled();
  });

  it("cancel stops the stream", () => {
    const onDone = vi.fn();
    const handle = streamChat(body, {
      onToken: () => {},
      onDone,
      onError: () => {},
    });
    const ws = MockWebSocket.last();
    ws.open();
    handle.cancel();
    expect(ws.readyState).toBe(MockWebSocket.CLOSED);
  });
});
