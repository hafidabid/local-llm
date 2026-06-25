import { lazy, Suspense, useState } from "react";
import { motion } from "framer-motion";
import { Loader2, Menu, PanelRightClose, PanelRightOpen } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { useUiStore, type View } from "@/store/uiStore";
import { useLiveMetrics } from "@/features/telemetry/useLiveMetrics";
import { Sidebar } from "./Sidebar";
import { Inspector } from "./Inspector";
import { ThemeToggle } from "./ThemeToggle";
import { ConnectivityControl } from "./ConnectivityControl";
import { ErrorBoundary } from "./ErrorBoundary";
import { ChatView } from "@/features/chat/ChatView";

// Code-split the heavier secondary views out of the initial bundle.
const ModelsView = lazy(() =>
  import("@/features/models/ModelsView").then((m) => ({ default: m.ModelsView })),
);
const DocumentsView = lazy(() =>
  import("@/features/documents/DocumentsView").then((m) => ({
    default: m.DocumentsView,
  })),
);
const SettingsView = lazy(() =>
  import("@/features/settings/SettingsView").then((m) => ({
    default: m.SettingsView,
  })),
);

function ViewFallback() {
  return (
    <div className="flex h-full items-center justify-center text-muted-foreground">
      <Loader2 className="h-5 w-5 animate-spin" />
    </div>
  );
}

const TITLES: Record<View, string> = {
  chat: "Chat",
  models: "Models",
  documents: "Documents",
  settings: "Settings",
};

function ActiveView() {
  const view = useUiStore((s) => s.view);
  switch (view) {
    case "chat":
      return <ChatView />;
    case "models":
      return <ModelsView />;
    case "documents":
      return <DocumentsView />;
    case "settings":
      return <SettingsView />;
  }
}

export function AppShell() {
  useLiveMetrics();
  const view = useUiStore((s) => s.view);
  const inspectorOpen = useUiStore((s) => s.inspectorOpen);
  const toggleInspector = useUiStore((s) => s.toggleInspector);

  const [mobileSidebar, setMobileSidebar] = useState(false);
  const [mobileInspector, setMobileInspector] = useState(false);

  const showInspector = view === "chat";

  return (
    <div className="flex h-full w-full overflow-hidden bg-background">
      {/* Left sidebar (desktop) */}
      <aside className="hidden w-64 shrink-0 border-r border-border md:block">
        <Sidebar />
      </aside>

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-2 border-b border-border bg-card/50 px-3 py-2 backdrop-blur">
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon-sm"
              className="md:hidden"
              onClick={() => setMobileSidebar(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </Button>
            <span className="text-sm font-semibold">{TITLES[view]}</span>
          </div>
          <div className="flex items-center gap-2">
            <ConnectivityControl />
            <ThemeToggle />
            {showInspector && (
              <Button
                variant="ghost"
                size="icon-sm"
                className="hidden lg:inline-flex"
                onClick={toggleInspector}
                aria-label={
                  inspectorOpen ? "Hide inspector" : "Show inspector"
                }
              >
                {inspectorOpen ? (
                  <PanelRightClose className="h-4 w-4" />
                ) : (
                  <PanelRightOpen className="h-4 w-4" />
                )}
              </Button>
            )}
            {showInspector && (
              <Button
                variant="ghost"
                size="icon-sm"
                className="lg:hidden"
                onClick={() => setMobileInspector(true)}
                aria-label="Open inspector"
              >
                <PanelRightOpen className="h-4 w-4" />
              </Button>
            )}
          </div>
        </header>

        <main className="min-h-0 flex-1">
          <ErrorBoundary label={TITLES[view]}>
            <Suspense fallback={<ViewFallback />}>
              <ActiveView />
            </Suspense>
          </ErrorBoundary>
        </main>
      </div>

      {/* Right inspector (desktop, chat only) */}
      {showInspector && inspectorOpen && (
        <motion.aside
          initial={{ width: 0, opacity: 0 }}
          animate={{ width: 340, opacity: 1 }}
          exit={{ width: 0, opacity: 0 }}
          className="hidden shrink-0 overflow-hidden border-l border-border lg:block"
        >
          <div className="w-[340px]">
            <ErrorBoundary label="Inspector">
              <Inspector />
            </ErrorBoundary>
          </div>
        </motion.aside>
      )}

      {/* Mobile sidebar drawer */}
      <Sheet open={mobileSidebar} onOpenChange={setMobileSidebar}>
        <SheetContent side="left" className="w-72 p-0">
          <SheetTitle className="sr-only">Navigation</SheetTitle>
          <Sidebar onNavigate={() => setMobileSidebar(false)} />
        </SheetContent>
      </Sheet>

      {/* Mobile inspector drawer */}
      <Sheet open={mobileInspector} onOpenChange={setMobileInspector}>
        <SheetContent side="right" className="w-80 p-0">
          <SheetTitle className="sr-only">Inspector</SheetTitle>
          <ErrorBoundary label="Inspector">
            <Inspector />
          </ErrorBoundary>
        </SheetContent>
      </Sheet>
    </div>
  );
}
