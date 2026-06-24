import { useEffect, useMemo } from "react";
import { AnimatePresence } from "framer-motion";
import { ArrowDown, MessageSquare, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/StateViews";
import { useUiStore } from "@/store/uiStore";
import { useAutoScroll } from "@/hooks/useAutoScroll";
import { useSettings } from "@/features/settings/useSettings";
import { useActiveModel } from "@/features/models/useModels";
import { useCreateConversation } from "./useConversations";
import { useChat } from "./useChat";
import { MessageBubble } from "./MessageBubble";
import { ChatInput } from "./ChatInput";

export function ChatView() {
  const activeConversationId = useUiStore((s) => s.activeConversationId);
  const setActiveConversation = useUiStore((s) => s.setActiveConversation);
  const temperature = useUiStore((s) => s.temperature);
  const setTemperature = useUiStore((s) => s.setTemperature);
  const ragEnabled = useUiStore((s) => s.ragEnabled);
  const selectedDocumentIds = useUiStore((s) => s.selectedDocumentIds);

  const { data: settings } = useSettings();
  const activeModel = useActiveModel();
  const createConversation = useCreateConversation();

  const {
    messages,
    isStreaming,
    isLoadingHistory,
    historyError,
    send,
    cancel,
    retryLast,
    refetchHistory,
  } = useChat(activeConversationId);

  // Initialize temperature from settings on first load.
  useEffect(() => {
    if (settings) setTemperature(settings.default_temperature);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [settings?.default_temperature]);

  const { ref, pinned, onScroll, scrollToBottom } = useAutoScroll<HTMLDivElement>(
    messages.map((m) => m.content).join("|"),
  );

  const sendOpts = useMemo(
    () => ({
      temperature,
      model: activeModel?.id,
      useRag: ragEnabled,
      documentIds: selectedDocumentIds,
    }),
    [temperature, activeModel?.id, ragEnabled, selectedDocumentIds],
  );

  const handleSend = async (text: string) => {
    if (!activeConversationId) {
      // Lazily create a conversation so the message lands somewhere persistent.
      try {
        const conv = await createConversation.mutateAsync({
          title: text.slice(0, 40),
          model_id: activeModel?.id,
        });
        setActiveConversation(conv.id);
        // Defer send to next tick so the hook re-keys to the new conversation.
        setTimeout(() => send(text, sendOpts), 0);
        return;
      } catch {
        // Conversation endpoint unavailable -> still allow a transient chat.
        toast.message("Chatting without saving", {
          description: "Conversation history is unavailable right now.",
        });
      }
    }
    send(text, sendOpts);
  };

  const isEmpty = messages.length === 0;

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between gap-3 border-b border-border px-4 py-2.5">
        <div className="flex items-center gap-2">
          <MessageSquare className="h-4 w-4 text-primary" />
          <h1 className="text-sm font-semibold">Chat</h1>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          {activeModel ? (
            <Badge variant="muted">{activeModel.id}</Badge>
          ) : (
            <Badge variant="muted">no active model</Badge>
          )}
          {ragEnabled && <Badge variant="default">RAG</Badge>}
        </div>
      </header>

      <div className="relative flex-1 overflow-hidden">
        <div
          ref={ref}
          onScroll={onScroll}
          className="scrollbar-thin h-full overflow-y-auto px-4 py-6"
        >
          <div className="mx-auto flex max-w-3xl flex-col gap-5">
            {isLoadingHistory ? (
              <div className="space-y-4">
                {[0, 1, 2].map((i) => (
                  <div key={i} className="flex gap-3">
                    <Skeleton className="h-8 w-8 rounded-full" />
                    <Skeleton className="h-16 flex-1 rounded-2xl" />
                  </div>
                ))}
              </div>
            ) : historyError ? (
              <ErrorState
                title="Couldn't load this conversation"
                description="The backend may be unreachable."
                onRetry={refetchHistory}
              />
            ) : isEmpty ? (
              <EmptyState
                icon={<Sparkles className="h-6 w-6" />}
                title="Start a conversation"
                description="Ask anything. Responses stream locally from your active model. Toggle RAG to ground answers in your documents."
              />
            ) : (
              <AnimatePresence initial={false}>
                {messages.map((m) => (
                  <MessageBubble
                    key={m.id}
                    message={m}
                    onRetry={
                      m.status === "error"
                        ? () => retryLast(sendOpts)
                        : undefined
                    }
                  />
                ))}
              </AnimatePresence>
            )}
          </div>
        </div>

        {!pinned && (
          <Button
            size="icon-sm"
            variant="secondary"
            onClick={scrollToBottom}
            aria-label="Scroll to latest"
            className="absolute bottom-4 left-1/2 -translate-x-1/2 rounded-full shadow"
          >
            <ArrowDown className="h-4 w-4" />
          </Button>
        )}
      </div>

      <div className="border-t border-border px-4 py-3">
        <div className="mx-auto max-w-3xl">
          <ChatInput
            onSend={handleSend}
            onCancel={cancel}
            isStreaming={isStreaming}
          />
          <p className="mt-1.5 text-center text-[11px] text-muted-foreground">
            Temperature {temperature.toFixed(2)} · model output may be
            inaccurate.
          </p>
        </div>
      </div>
    </div>
  );
}
