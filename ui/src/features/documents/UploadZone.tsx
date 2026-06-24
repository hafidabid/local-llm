import { useCallback, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Loader2, UploadCloud } from "lucide-react";
import { toast } from "sonner";
import { documentsApi } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import { cn } from "@/lib/utils";

const ACCEPTED = [".pdf", ".docx", ".pptx", ".md"];
const ACCEPTED_LABEL = "PDF, DOCX, PPTX, MD";
const MAX_BYTES = 50 * 1024 * 1024; // 50 MB

function isAccepted(file: File): boolean {
  const name = file.name.toLowerCase();
  return ACCEPTED.some((ext) => name.endsWith(ext));
}

interface ActiveUpload {
  name: string;
  progress: number;
}

export function UploadZone() {
  const qc = useQueryClient();
  const [dragging, setDragging] = useState(false);
  const [active, setActive] = useState<ActiveUpload | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const upload = useCallback(
    async (file: File) => {
      if (!isAccepted(file)) {
        toast.error("Unsupported file type", {
          description: `Supported types: ${ACCEPTED_LABEL}.`,
        });
        return;
      }
      if (file.size > MAX_BYTES) {
        toast.error("File too large", {
          description: `${file.name} exceeds the 50 MB limit.`,
        });
        return;
      }
      setActive({ name: file.name, progress: 0 });
      try {
        await documentsApi.upload(file, (p) =>
          setActive((a) => (a ? { ...a, progress: p } : a)),
        );
        toast.success(`Uploaded ${file.name}`);
        void qc.invalidateQueries({ queryKey: queryKeys.documents });
      } catch (err) {
        toast.error("Upload failed", {
          description:
            err instanceof Error
              ? err.message
              : "The backend may be unreachable. Try again.",
        });
      } finally {
        setActive(null);
      }
    },
    [qc],
  );

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const files = Array.from(e.dataTransfer.files);
    files.forEach((f) => void upload(f));
  };

  return (
    <div>
      <motion.div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) =>
          (e.key === "Enter" || e.key === " ") && inputRef.current?.click()
        }
        aria-label={`Upload documents. Supported types: ${ACCEPTED_LABEL}`}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          dragging
            ? "border-primary bg-accent/40"
            : "border-border hover:border-primary/50 hover:bg-muted/40",
        )}
      >
        {active ? (
          <>
            <Loader2 className="h-7 w-7 animate-spin text-primary" />
            <p className="text-sm font-medium">Uploading {active.name}</p>
            <div className="h-1.5 w-48 overflow-hidden rounded-full bg-muted">
              <div
                className="h-full bg-primary transition-all"
                style={{ width: `${active.progress}%` }}
              />
            </div>
          </>
        ) : (
          <>
            <div className="rounded-full bg-primary/10 p-3 text-primary">
              <UploadCloud className="h-6 w-6" />
            </div>
            <p className="text-sm font-medium">
              Drop files or click to upload
            </p>
            <p className="text-xs text-muted-foreground">{ACCEPTED_LABEL}</p>
          </>
        )}
      </motion.div>
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED.join(",")}
        multiple
        className="hidden"
        onChange={(e) => {
          Array.from(e.target.files ?? []).forEach((f) => void upload(f));
          e.target.value = "";
        }}
      />
    </div>
  );
}
