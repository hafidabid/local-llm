import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { streamChat, type StreamHandle } from "@/lib/chatStream";
import { useMetricsStore } from "@/store/metricsStore";
import { queryKeys } from "@/lib/queryKeys";
import { uid } from "@/lib/utils";
import type { ChatMessage, ChatRequestBody } from "@/types/api";
import type { ChatUiMessage } from "./types";
import { useConversation } from "./useConversations";

export interface SendOptions {
  temperature: number;
  model?: string;
  useRag?: boolean;
  documentIds?: string[];
}

interface UseChatResult {
  messages: ChatUiMessage[];
  isStreaming: boolean;
  isLoadingHistory: boolean;
  historyError: boolean;
  send: (text: string, opts: SendOptions) => void;
  cancel: () => void;
  retryLast: (opts: SendOptions) => void;
  refetchHistory: () => void;
}

export function useChat(conversationId: string | null): UseChatResult {
  const qc = useQueryClient();
  const recordUsage = useMetricsStore((s) => s.recordUsage);

  const {
    data: detail,
    isLoading: isLoadingHistory,
    isError: historyError,
    refetch,
  } = useConversation(conversationId);

  // Local streaming/optimistic overlay keyed by conversation id so switching
  // conversations mid-stream detaches the in-progress view.
  const [localByConv, setLocalByConv] = useState<
    Record<string, ChatUiMessage[]>
  >({});
  const [streamingConv, setStreamingConv] = useState<string | null>(null);
  const handleRef = useRef<StreamHandle | null>(null);
  const lastSendRef = useRef<{ text: string; opts: SendOptions } | null>(null);

  const convKey = conversationId ?? "__draft__";
  const local = localByConv[convKey] ?? [];

  const historyMessages: ChatUiMessage[] = (detail?.messages ?? []).map((m) => ({
    id: m.id,
    role: m.role,
    content: m.content,
    status: "complete" as const,
  }));

  const messages = [...historyMessages, ...local];
  const isStreaming = streamingConv === convKey;

  const update = useCallback(
    (key: string, fn: (prev: ChatUiMessage[]) => ChatUiMessage[]) => {
      setLocalByConv((prev) => ({ ...prev, [key]: fn(prev[key] ?? []) }));
    },
    [],
  );

  const runStream = useCallback(
    (key: string, text: string, opts: SendOptions, userId: string, assistantId: string) => {
      // Build the message history for the request from existing visible
      // messages plus the new user turn.
      const priorHistory: ChatMessage[] = [
        ...(detail?.messages ?? []).map((m) => ({
          role: m.role,
          content: m.content,
        })),
        ...(localByConv[key] ?? [])
          .filter((m) => m.id !== userId && m.id !== assistantId && m.status === "complete")
          .map((m) => ({ role: m.role, content: m.content })),
        { role: "user" as const, content: text },
      ];

      const body: ChatRequestBody = {
        messages: priorHistory,
        model: opts.model,
        temperature: opts.temperature,
        conversation_id: conversationId ?? undefined,
        ...(opts.useRag ? { use_rag: true } : {}),
        ...(opts.useRag && opts.documentIds?.length
          ? { document_ids: opts.documentIds }
          : {}),
      };

      setStreamingConv(key);
      handleRef.current = streamChat(body, {
        onToken: (tok) => {
          update(key, (prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, content: m.content + tok, status: "streaming" }
                : m,
            ),
          );
        },
        onDone: ({ usage, citations }) => {
          if (usage) recordUsage(usage);
          update(key, (prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, status: "complete", usage, citations }
                : m,
            ),
          );
          setStreamingConv(null);
          handleRef.current = null;
          if (conversationId) {
            void qc.invalidateQueries({
              queryKey: queryKeys.conversation(conversationId),
            });
          }
        },
        onError: (message) => {
          update(key, (prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, status: "error", error: message }
                : m,
            ),
          );
          setStreamingConv(null);
          handleRef.current = null;
        },
        onDisconnect: () => {
          update(key, (prev) =>
            prev.map((m) =>
              m.id === assistantId && m.status === "streaming"
                ? {
                    ...m,
                    status: "error",
                    error: "Connection lost. Retry to continue.",
                  }
                : m,
            ),
          );
          setStreamingConv(null);
          handleRef.current = null;
        },
      });
    },
    [conversationId, detail, localByConv, qc, recordUsage, update],
  );

  const send = useCallback(
    (text: string, opts: SendOptions) => {
      const trimmed = text.trim();
      if (!trimmed || isStreaming) return;
      lastSendRef.current = { text: trimmed, opts };

      const userId = uid("u");
      const assistantId = uid("a");
      update(convKey, (prev) => [
        ...prev,
        { id: userId, role: "user", content: trimmed, status: "complete" },
        { id: assistantId, role: "assistant", content: "", status: "pending" },
      ]);

      runStream(convKey, trimmed, opts, userId, assistantId);
    },
    [convKey, isStreaming, runStream, update],
  );

  const cancel = useCallback(() => {
    handleRef.current?.cancel();
    handleRef.current = null;
    update(convKey, (prev) =>
      prev.map((m) =>
        m.status === "streaming" || m.status === "pending"
          ? { ...m, status: "cancelled" }
          : m,
      ),
    );
    setStreamingConv(null);
  }, [convKey, update]);

  const retryLast = useCallback(
    (opts: SendOptions) => {
      const last = lastSendRef.current;
      if (!last || isStreaming) return;
      // Drop the failed assistant placeholder(s), keep the user message.
      update(convKey, (prev) => {
        const cleaned = [...prev];
        while (
          cleaned.length &&
          cleaned[cleaned.length - 1].role === "assistant" &&
          (cleaned[cleaned.length - 1].status === "error" ||
            cleaned[cleaned.length - 1].status === "cancelled")
        ) {
          cleaned.pop();
        }
        return cleaned;
      });
      const userId = uid("u");
      const assistantId = uid("a");
      update(convKey, (prev) => [
        ...prev,
        { id: assistantId, role: "assistant", content: "", status: "pending" },
      ]);
      runStream(convKey, last.text, opts, userId, assistantId);
    },
    [convKey, isStreaming, runStream, update],
  );

  // Cancel any in-flight stream on unmount.
  useEffect(() => {
    return () => {
      handleRef.current?.cancel();
    };
  }, []);

  return {
    messages,
    isStreaming,
    isLoadingHistory: !!conversationId && isLoadingHistory,
    historyError: !!conversationId && historyError,
    send,
    cancel,
    retryLast,
    refetchHistory: () => void refetch(),
  };
}
