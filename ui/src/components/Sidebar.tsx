import {
  Box,
  FolderOpen,
  MessageSquare,
  Settings as SettingsIcon,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useUiStore, type View } from "@/store/uiStore";
import { ConversationSidebar } from "@/features/chat/ConversationSidebar";

const NAV: { view: View; label: string; icon: React.ReactNode }[] = [
  { view: "chat", label: "Chat", icon: <MessageSquare className="h-4 w-4" /> },
  { view: "models", label: "Models", icon: <Box className="h-4 w-4" /> },
  {
    view: "documents",
    label: "Documents",
    icon: <FolderOpen className="h-4 w-4" />,
  },
  {
    view: "settings",
    label: "Settings",
    icon: <SettingsIcon className="h-4 w-4" />,
  },
];

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const view = useUiStore((s) => s.view);
  const setView = useUiStore((s) => s.setView);

  return (
    <div className="flex h-full flex-col bg-card">
      <div className="flex items-center gap-2 px-4 py-3">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
          <Sparkles className="h-4 w-4" />
        </div>
        <div className="leading-tight">
          <p className="text-sm font-semibold">Lumen</p>
          <p className="text-[11px] text-muted-foreground">Local LLM Studio</p>
        </div>
      </div>

      <nav className="px-2 py-1" aria-label="Primary">
        <ul className="space-y-0.5">
          {NAV.map((item) => (
            <li key={item.view}>
              <button
                type="button"
                aria-current={view === item.view ? "page" : undefined}
                onClick={() => {
                  setView(item.view);
                  onNavigate?.();
                }}
                className={cn(
                  "flex w-full items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  view === item.view
                    ? "bg-accent text-accent-foreground"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground",
                )}
              >
                {item.icon}
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <div className="my-2 px-4">
        <div className="h-px bg-border" />
      </div>

      <p className="px-4 pb-1 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
        Conversations
      </p>
      <div className="min-h-0 flex-1">
        <ConversationSidebar />
      </div>
    </div>
  );
}
