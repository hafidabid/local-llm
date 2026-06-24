import { motion, AnimatePresence } from "framer-motion";
import {
  CheckCircle2,
  FileText,
  FolderOpen,
  Loader2,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/StateViews";
import { cn, formatBytes } from "@/lib/utils";
import { useUiStore } from "@/store/uiStore";
import { UploadZone } from "./UploadZone";
import { SearchPanel } from "./SearchPanel";
import { useDeleteDocument, useDocuments } from "./useDocuments";
import type { DocumentRecord } from "@/types/api";

function statusBadge(status: DocumentRecord["status"]) {
  if (status === "ready")
    return (
      <Badge variant="success">
        <CheckCircle2 className="h-3 w-3" /> ready
      </Badge>
    );
  if (status === "error") return <Badge variant="destructive">error</Badge>;
  return (
    <Badge variant="muted">
      <Loader2 className="h-3 w-3 animate-spin" /> {status}
    </Badge>
  );
}

export function DocumentsView() {
  const { data, isLoading, isError, refetch } = useDocuments();
  const deleteDoc = useDeleteDocument();

  const ragEnabled = useUiStore((s) => s.ragEnabled);
  const setRagEnabled = useUiStore((s) => s.setRagEnabled);
  const selectedDocumentIds = useUiStore((s) => s.selectedDocumentIds);
  const toggleSelected = useUiStore((s) => s.toggleSelectedDocument);

  const docs = data ?? [];
  const hasDocs = docs.length > 0;

  const onToggleRag = (next: boolean) => {
    if (next && !hasDocs) {
      toast.message("Upload a document first", {
        description: "RAG needs at least one document to retrieve from.",
      });
      return;
    }
    setRagEnabled(next);
  };

  const onDelete = async (d: DocumentRecord) => {
    try {
      await deleteDoc.mutateAsync(d.id);
    } catch {
      toast.error("Couldn't delete document");
    }
  };

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-2 border-b border-border px-4 py-2.5">
        <FolderOpen className="h-4 w-4 text-primary" />
        <h1 className="text-sm font-semibold">Documents</h1>
      </header>

      <div className="scrollbar-thin flex-1 overflow-y-auto p-4">
        <div className="mx-auto max-w-5xl space-y-6">
          <UploadZone />

          <Card>
            <CardContent className="flex items-center justify-between gap-3 p-4">
              <div>
                <Label className="text-sm font-medium">
                  Retrieval-augmented generation
                </Label>
                <p className="text-xs text-muted-foreground">
                  Ground chat answers in your uploaded documents.
                  {selectedDocumentIds.length > 0 &&
                    ` Scoped to ${selectedDocumentIds.length} document(s).`}
                </p>
              </div>
              <Switch
                checked={ragEnabled}
                onCheckedChange={onToggleRag}
                aria-label="Toggle RAG"
              />
            </CardContent>
          </Card>

          <div>
            <h2 className="mb-2 text-sm font-semibold">Your documents</h2>
            {isLoading ? (
              <div className="space-y-2">
                {[0, 1, 2].map((i) => (
                  <Skeleton key={i} className="h-16 w-full" />
                ))}
              </div>
            ) : isError ? (
              <ErrorState
                title="Couldn't load documents"
                onRetry={() => void refetch()}
              />
            ) : !hasDocs ? (
              <EmptyState
                icon={<FileText className="h-6 w-6" />}
                title="No documents yet"
                description="Upload a PDF, DOCX, PPTX, or Markdown file to get started."
              />
            ) : (
              <ul className="space-y-2">
                <AnimatePresence initial={false}>
                  {docs.map((d) => {
                    const selected = selectedDocumentIds.includes(d.id);
                    return (
                      <motion.li
                        key={d.id}
                        layout
                        initial={{ opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0 }}
                        exit={{ opacity: 0 }}
                      >
                        <Card
                          className={cn(
                            "transition-colors",
                            selected && "border-primary/60",
                          )}
                        >
                          <CardContent className="flex items-center gap-3 p-3">
                            <button
                              type="button"
                              onClick={() => toggleSelected(d.id)}
                              className={cn(
                                "flex h-9 w-9 shrink-0 items-center justify-center rounded-md transition-colors",
                                selected
                                  ? "bg-primary text-primary-foreground"
                                  : "bg-muted text-muted-foreground",
                              )}
                              aria-pressed={selected}
                              aria-label={`Scope RAG to ${d.filename}`}
                            >
                              <FileText className="h-4 w-4" />
                            </button>
                            <div className="min-w-0 flex-1">
                              <p className="truncate text-sm font-medium">
                                {d.filename}
                              </p>
                              <p className="text-xs text-muted-foreground">
                                {[
                                  d.mime_type?.split("/").pop(),
                                  formatBytes(d.byte_size),
                                  d.page_count && `${d.page_count} pages`,
                                ]
                                  .filter(Boolean)
                                  .join(" · ")}
                              </p>
                            </div>
                            {statusBadge(d.status)}
                            <Button
                              variant="ghost"
                              size="icon-sm"
                              onClick={() => onDelete(d)}
                              aria-label={`Delete ${d.filename}`}
                            >
                              <Trash2 className="h-4 w-4 text-destructive" />
                            </Button>
                          </CardContent>
                        </Card>
                      </motion.li>
                    );
                  })}
                </AnimatePresence>
              </ul>
            )}
          </div>

          <div>
            <h2 className="mb-2 text-sm font-semibold">Search</h2>
            <SearchPanel />
          </div>
        </div>
      </div>
    </div>
  );
}
