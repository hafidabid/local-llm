import { useState } from "react";
import { motion } from "framer-motion";
import {
  CheckCircle2,
  CircleDashed,
  Download,
  HardDriveDownload,
  Loader2,
  Box,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/StateViews";
import { ApiError } from "@/lib/http";
import { cn, formatBytes } from "@/lib/utils";
import { useSettings, isOnlineMode } from "@/features/settings/useSettings";
import { TelemetryDashboard } from "@/features/telemetry/TelemetryDashboard";
import {
  useDownloadModel,
  useModels,
  useSelectModel,
} from "./useModels";
import type { ModelInfo, ModelStatus } from "@/types/api";

const statusMeta: Record<
  ModelStatus,
  { variant: "success" | "default" | "muted" | "warning"; label: string }
> = {
  loaded: { variant: "success", label: "loaded" },
  downloaded: { variant: "default", label: "downloaded" },
  available: { variant: "muted", label: "available" },
  missing: { variant: "warning", label: "missing" },
};

export function ModelsView() {
  const { data, isLoading, isError, refetch } = useModels();
  const { data: settings } = useSettings();
  const online = isOnlineMode(settings);
  const selectModel = useSelectModel();
  const downloadModel = useDownloadModel();
  const [downloading, setDownloading] = useState<Record<string, boolean>>({});

  const onSelect = async (m: ModelInfo) => {
    if (m.is_active) return;
    try {
      await selectModel.mutateAsync(m.id);
      toast.success(`Activated ${m.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.isConflict) {
        toast.warning("Model must be downloaded first", {
          description: err.message,
        });
      } else {
        toast.error("Couldn't switch model", {
          description: err instanceof Error ? err.message : undefined,
        });
      }
    }
  };

  const onDownload = async (m: ModelInfo) => {
    if (!online) {
      toast.warning("Downloads require online mode", {
        description: "Switch connectivity to online or auto to download models.",
      });
      return;
    }
    setDownloading((d) => ({ ...d, [m.id]: true }));
    try {
      const res = await downloadModel.mutateAsync(m.id);
      if (res?.warning) {
        toast.warning(res.warning);
      } else {
        toast.success(`Download started for ${m.id}`);
      }
    } catch (err) {
      if (err instanceof ApiError && err.isConflict) {
        toast.warning("Download unavailable offline", { description: err.message });
      } else {
        toast.error("Download failed", {
          description: err instanceof Error ? err.message : undefined,
        });
      }
    } finally {
      setDownloading((d) => ({ ...d, [m.id]: false }));
    }
  };

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-2 border-b border-border px-4 py-2.5">
        <Box className="h-4 w-4 text-primary" />
        <h1 className="text-sm font-semibold">Models</h1>
      </header>

      <div className="scrollbar-thin flex-1 overflow-y-auto p-4">
        <div className="mx-auto grid max-w-5xl gap-6 lg:grid-cols-[1fr,320px]">
          <div className="space-y-3">
            {isLoading ? (
              [0, 1, 2].map((i) => <Skeleton key={i} className="h-24 w-full" />)
            ) : isError ? (
              <ErrorState
                title="Couldn't load models"
                description="The model registry may be unreachable."
                onRetry={() => void refetch()}
              />
            ) : !data || data.length === 0 ? (
              <EmptyState
                icon={<Box className="h-6 w-6" />}
                title="No models registered"
                description="No models are available in the registry yet."
              />
            ) : (
              data.map((m) => {
                const meta = statusMeta[m.status] ?? statusMeta.available;
                const isMissing = m.status === "missing";
                const isPending =
                  downloading[m.id] || (downloadModel.isPending && downloadModel.variables === m.id);
                return (
                  <motion.div
                    key={m.id}
                    layout
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                  >
                    <Card
                      className={cn(
                        "transition-colors",
                        m.is_active && "border-primary/60 ring-1 ring-primary/30",
                      )}
                    >
                      <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="truncate font-medium">{m.id}</span>
                            <Badge variant={meta.variant}>
                              {m.status === "loaded" ? (
                                <CheckCircle2 className="h-3 w-3" />
                              ) : (
                                <CircleDashed className="h-3 w-3" />
                              )}
                              {meta.label}
                            </Badge>
                            {m.is_active && (
                              <Badge variant="default">active</Badge>
                            )}
                          </div>
                          <p className="text-xs text-muted-foreground">
                            {[
                              m.params && `${m.params} params`,
                              m.quant,
                              m.context_length && `${m.context_length} ctx`,
                              m.size_bytes && formatBytes(m.size_bytes),
                            ]
                              .filter(Boolean)
                              .join(" · ") || "—"}
                          </p>
                        </div>

                        <div className="flex items-center gap-2">
                          {isMissing ? (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => onDownload(m)}
                              disabled={isPending || !online}
                              title={
                                online ? "Download model" : "Requires online mode"
                              }
                            >
                              {isPending ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              ) : (
                                <Download className="h-3.5 w-3.5" />
                              )}
                              {isPending ? "Downloading" : "Download"}
                            </Button>
                          ) : (
                            <Button
                              size="sm"
                              variant={m.is_active ? "secondary" : "default"}
                              onClick={() => onSelect(m)}
                              disabled={m.is_active || selectModel.isPending}
                            >
                              {m.is_active ? "Active" : "Activate"}
                            </Button>
                          )}
                        </div>
                      </CardContent>
                    </Card>
                  </motion.div>
                );
              })
            )}

            {!online && (
              <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <HardDriveDownload className="h-3.5 w-3.5" />
                Offline mode: model downloads are disabled.
              </p>
            )}
          </div>

          <div className="lg:sticky lg:top-0">
            <TelemetryDashboard />
          </div>
        </div>
      </div>
    </div>
  );
}
