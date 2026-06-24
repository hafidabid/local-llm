import { FileText } from "lucide-react";
import type { Citation } from "@/types/api";

export function Citations({ citations }: { citations?: Citation[] }) {
  if (!citations || citations.length === 0) return null;
  return (
    <div className="mt-3 space-y-1.5 border-t border-border/60 pt-3">
      <p className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
        Sources
      </p>
      <ul className="flex flex-wrap gap-2">
        {citations.map((c, i) => (
          <li key={c.document_id ?? c.title ?? i}>
            <span className="inline-flex max-w-[16rem] items-center gap-1.5 rounded-md border border-border bg-muted/50 px-2 py-1 text-xs">
              <FileText className="h-3 w-3 shrink-0 text-primary" />
              <span className="truncate" title={c.snippet ?? c.title}>
                {c.title ?? c.source ?? c.document_id ?? `Source ${i + 1}`}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
