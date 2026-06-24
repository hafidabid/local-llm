import { motion } from "framer-motion";
import { AlertCircle, Bot, RotateCw, User } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn, formatDuration } from "@/lib/utils";
import { Markdown } from "./Markdown";
import { Citations } from "./Citations";
import type { ChatUiMessage } from "./types";

function TypingDots() {
  return (
    <span className="inline-flex items-center gap-1 py-1" aria-label="Generating">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className="h-1.5 w-1.5 rounded-full bg-muted-foreground"
          animate={{ opacity: [0.3, 1, 0.3] }}
          transition={{ duration: 1, repeat: Infinity, delay: i * 0.2 }}
        />
      ))}
    </span>
  );
}

export function MessageBubble({
  message,
  onRetry,
}: {
  message: ChatUiMessage;
  onRetry?: () => void;
}) {
  const isUser = message.role === "user";
  const showTyping =
    message.status === "pending" ||
    (message.status === "streaming" && message.content.length === 0);

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className={cn("flex gap-3", isUser ? "flex-row-reverse" : "flex-row")}
    >
      <div
        className={cn(
          "mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full",
          isUser
            ? "bg-primary text-primary-foreground"
            : "bg-secondary text-secondary-foreground",
        )}
        aria-hidden="true"
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>

      <div
        className={cn(
          "min-w-0 max-w-[min(46rem,85%)] rounded-2xl px-4 py-2.5",
          isUser
            ? "bg-primary text-primary-foreground"
            : "border border-border bg-card",
        )}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap break-words text-sm">
            {message.content}
          </p>
        ) : showTyping ? (
          <TypingDots />
        ) : (
          <Markdown content={message.content} />
        )}

        {!isUser && <Citations citations={message.citations} />}

        {message.status === "error" && (
          <div className="mt-2 flex items-center gap-2 text-xs text-destructive">
            <AlertCircle className="h-3.5 w-3.5" />
            <span>{message.error ?? "Generation failed."}</span>
            {onRetry && (
              <Button
                variant="ghost"
                size="sm"
                className="h-6 px-2 text-xs"
                onClick={onRetry}
              >
                <RotateCw className="h-3 w-3" />
                Retry
              </Button>
            )}
          </div>
        )}

        {message.status === "cancelled" && (
          <p className="mt-2 text-xs italic text-muted-foreground">
            Generation stopped.
          </p>
        )}

        {message.status === "complete" && message.usage && (
          <p className="mt-2 text-[11px] text-muted-foreground">
            {message.usage.completion_tokens} tok ·{" "}
            {message.usage.tokens_per_second.toFixed(1)} tok/s ·{" "}
            {formatDuration(message.usage.latency_seconds)}
          </p>
        )}
      </div>
    </motion.div>
  );
}
