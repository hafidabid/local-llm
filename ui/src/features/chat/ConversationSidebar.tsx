import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  MessageSquarePlus,
  MoreHorizontal,
  Pencil,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { EmptyState, ErrorState } from "@/components/StateViews";
import { cn, relativeTime } from "@/lib/utils";
import { useUiStore } from "@/store/uiStore";
import {
  useConversations,
  useCreateConversation,
  useDeleteConversation,
  useRenameConversation,
} from "./useConversations";
import type { Conversation } from "@/types/api";

export function ConversationSidebar() {
  const { data, isLoading, isError, refetch } = useConversations();
  const activeId = useUiStore((s) => s.activeConversationId);
  const setActive = useUiStore((s) => s.setActiveConversation);
  const setView = useUiStore((s) => s.setView);

  const createConversation = useCreateConversation();
  const renameConversation = useRenameConversation();
  const deleteConversation = useDeleteConversation();

  const [renameTarget, setRenameTarget] = useState<Conversation | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<Conversation | null>(null);

  const newChat = async () => {
    setView("chat");
    try {
      const conv = await createConversation.mutateAsync({ title: "New chat" });
      setActive(conv.id);
    } catch {
      // No persistence backend -> draft chat with no id.
      setActive(null);
      toast.message("New chat", {
        description: "Saving is unavailable; this chat won't be stored.",
      });
    }
  };

  const submitRename = async () => {
    if (!renameTarget || !renameValue.trim()) return;
    try {
      await renameConversation.mutateAsync({
        id: renameTarget.id,
        title: renameValue.trim(),
      });
    } catch {
      toast.error("Couldn't rename conversation");
    }
    setRenameTarget(null);
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await deleteConversation.mutateAsync(deleteTarget.id);
      if (activeId === deleteTarget.id) setActive(null);
    } catch {
      toast.error("Couldn't delete conversation");
    }
    setDeleteTarget(null);
  };

  return (
    <div className="flex h-full flex-col">
      <div className="px-2 pb-2">
        <Button onClick={newChat} className="w-full justify-start gap-2">
          <MessageSquarePlus className="h-4 w-4" />
          New chat
        </Button>
      </div>

      <div className="scrollbar-thin flex-1 overflow-y-auto px-2">
        {isLoading ? (
          <div className="space-y-1.5 py-1">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-9 w-full" />
            ))}
          </div>
        ) : isError ? (
          <ErrorState
            className="py-8"
            title="Couldn't load chats"
            onRetry={() => void refetch()}
          />
        ) : !data || data.length === 0 ? (
          <EmptyState
            className="py-8"
            icon={<MessageSquarePlus className="h-5 w-5" />}
            title="No conversations yet"
            description="Start a new chat to begin."
          />
        ) : (
          <ul className="space-y-0.5 py-1">
            <AnimatePresence initial={false}>
              {data.map((c) => (
                <motion.li
                  key={c.id}
                  layout
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0, height: 0 }}
                  className={cn(
                    "group flex items-center rounded-md text-sm transition-colors",
                    activeId === c.id
                      ? "bg-accent text-accent-foreground"
                      : "hover:bg-muted",
                  )}
                >
                  <button
                    type="button"
                    onClick={() => {
                      setActive(c.id);
                      setView("chat");
                    }}
                    className="flex min-w-0 flex-1 flex-col items-start gap-0.5 px-2.5 py-1.5 text-left"
                  >
                    <span className="w-full truncate font-medium">
                      {c.title || "Untitled"}
                    </span>
                    {c.updated_at && (
                      <span className="text-[11px] text-muted-foreground">
                        {relativeTime(c.updated_at)}
                      </span>
                    )}
                  </button>
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        className="mr-1 opacity-0 group-hover:opacity-100 data-[state=open]:opacity-100"
                        aria-label="Conversation actions"
                      >
                        <MoreHorizontal className="h-4 w-4" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem
                        onClick={() => {
                          setRenameTarget(c);
                          setRenameValue(c.title);
                        }}
                      >
                        <Pencil className="h-4 w-4" /> Rename
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        className="text-destructive focus:text-destructive"
                        onClick={() => setDeleteTarget(c)}
                      >
                        <Trash2 className="h-4 w-4" /> Delete
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        )}
      </div>

      {/* Rename dialog */}
      <Dialog
        open={!!renameTarget}
        onOpenChange={(o) => !o && setRenameTarget(null)}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Rename conversation</DialogTitle>
          </DialogHeader>
          <Input
            value={renameValue}
            onChange={(e) => setRenameValue(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submitRename()}
            aria-label="Conversation title"
            autoFocus
          />
          <DialogFooter>
            <Button variant="ghost" onClick={() => setRenameTarget(null)}>
              Cancel
            </Button>
            <Button onClick={submitRename}>Save</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Delete dialog */}
      <Dialog
        open={!!deleteTarget}
        onOpenChange={(o) => !o && setDeleteTarget(null)}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete conversation?</DialogTitle>
            <DialogDescription>
              “{deleteTarget?.title}” will be permanently removed.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={confirmDelete}>
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
