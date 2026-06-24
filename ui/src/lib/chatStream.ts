import type {
  ChatRequestBody,
  Citation,
  Usage,
  WsChatEvent,
} from "@/types/api";

export interface StreamHandlers {
  onStart?: (info: { model: string; temperature: number }) => void;
  onToken: (text: string) => void;
  onDone: (payload: { usage?: Usage; citations?: Citation[] }) => void;
  onError: (message: string) => void;
  /** Fired when the transport drops mid-stream before "done". */
  onDisconnect?: () => void;
}

export interface StreamHandle {
  cancel: () => void;
}

function wsUrl(path: string): string {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${location.host}${path}`;
}

/**
 * Stream a chat completion. Primary transport is WS /ws/chat (structured
 * start/token/done/error). If the socket fails to open, falls back to SSE via
 * POST /v1/chat/completions (stream:true). Returns a handle to cancel.
 */
export function streamChat(
  body: ChatRequestBody,
  handlers: StreamHandlers,
): StreamHandle {
  let cancelled = false;
  let finished = false;
  let socket: WebSocket | null = null;
  let sseController: AbortController | null = null;

  const finish = () => {
    finished = true;
  };

  const startSse = () => {
    if (cancelled || finished) return;
    sseController = new AbortController();
    runSse(body, handlers, sseController.signal, finish);
  };

  try {
    socket = new WebSocket(wsUrl("/ws/chat"));
  } catch {
    startSse();
    return makeHandle();
  }

  let opened = false;
  const openTimeout = setTimeout(() => {
    if (!opened && socket) {
      // Never opened in time -> abandon WS, try SSE.
      try {
        socket.onclose = null;
        socket.close();
      } catch {
        /* noop */
      }
      socket = null;
      startSse();
    }
  }, 4000);

  socket.onopen = () => {
    opened = true;
    clearTimeout(openTimeout);
    if (cancelled) {
      socket?.close();
      return;
    }
    socket?.send(JSON.stringify(body));
  };

  socket.onmessage = (ev) => {
    if (cancelled) return;
    let evt: WsChatEvent;
    try {
      evt = JSON.parse(ev.data) as WsChatEvent;
    } catch {
      return;
    }
    switch (evt.type) {
      case "start":
        handlers.onStart?.({ model: evt.model, temperature: evt.temperature });
        break;
      case "token":
        handlers.onToken(evt.text);
        break;
      case "done":
        finish();
        handlers.onDone({ usage: evt.usage, citations: evt.citations });
        socket?.close();
        break;
      case "error":
        finish();
        handlers.onError(evt.message);
        socket?.close();
        break;
    }
  };

  socket.onerror = () => {
    if (!opened) {
      // Failed before opening -> SSE fallback.
      clearTimeout(openTimeout);
      socket = null;
      startSse();
    }
  };

  socket.onclose = () => {
    clearTimeout(openTimeout);
    if (cancelled || finished) return;
    if (opened) {
      // Dropped mid-stream after opening: keep partial, surface disconnect.
      handlers.onDisconnect?.();
    } else {
      startSse();
    }
  };

  function makeHandle(): StreamHandle {
    return {
      cancel: () => {
        cancelled = true;
        if (socket) {
          try {
            socket.onclose = null;
            socket.close();
          } catch {
            /* noop */
          }
        }
        sseController?.abort();
      },
    };
  }

  return makeHandle();
}

async function runSse(
  body: ChatRequestBody,
  handlers: StreamHandlers,
  signal: AbortSignal,
  finish: () => void,
) {
  try {
    const res = await fetch("/v1/chat/completions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model: body.model,
        messages: body.messages,
        temperature: body.temperature,
        max_tokens: body.max_tokens,
        stream: true,
      }),
      signal,
    });

    if (!res.ok || !res.body) {
      finish();
      handlers.onError(`Chat request failed (${res.status})`);
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let lastUsage: Usage | undefined;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed.startsWith("data:")) continue;
        const data = trimmed.slice(5).trim();
        if (data === "[DONE]") {
          finish();
          handlers.onDone({ usage: lastUsage });
          return;
        }
        try {
          const chunk = JSON.parse(data);
          const delta = chunk?.choices?.[0]?.delta?.content;
          if (typeof delta === "string" && delta) handlers.onToken(delta);
          if (chunk?.usage) lastUsage = chunk.usage as Usage;
        } catch {
          /* ignore keep-alive / partial */
        }
      }
    }
    finish();
    handlers.onDone({ usage: lastUsage });
  } catch (err) {
    if (signal.aborted) return; // user cancelled
    finish();
    handlers.onError(
      err instanceof Error ? err.message : "Streaming connection failed",
    );
  }
}
