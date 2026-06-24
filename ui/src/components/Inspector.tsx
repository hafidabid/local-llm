import { useMemo } from "react";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { TelemetryDashboard } from "@/features/telemetry/TelemetryDashboard";
import { useUiStore } from "@/store/uiStore";
import { useActiveModel, useModels } from "@/features/models/useModels";
import { useDocuments } from "@/features/documents/useDocuments";

/** Context-sensitive inspector: chat shows controls + telemetry. */
export function Inspector() {
  const view = useUiStore((s) => s.view);
  const temperature = useUiStore((s) => s.temperature);
  const setTemperature = useUiStore((s) => s.setTemperature);
  const ragEnabled = useUiStore((s) => s.ragEnabled);
  const setRagEnabled = useUiStore((s) => s.setRagEnabled);

  const activeModel = useActiveModel();
  const { data: models } = useModels();
  const { data: docs } = useDocuments();

  const loadedCount = useMemo(
    () => models?.filter((m) => m.status === "loaded").length ?? 0,
    [models],
  );
  const hasDocs = (docs?.length ?? 0) > 0;

  return (
    <div className="scrollbar-thin h-full overflow-y-auto p-4">
      <div className="space-y-4">
        {view === "chat" && (
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Generation</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label>Temperature</Label>
                  <span className="font-mono text-sm">
                    {temperature.toFixed(2)}
                  </span>
                </div>
                <Slider
                  value={[temperature]}
                  min={0}
                  max={2}
                  step={0.05}
                  onValueChange={([v]) => setTemperature(v)}
                  aria-label="Temperature"
                />
              </div>
              <div className="flex items-center justify-between">
                <Label htmlFor="rag-inspector" className="text-sm">
                  Use RAG
                </Label>
                <Switch
                  id="rag-inspector"
                  checked={ragEnabled}
                  disabled={!hasDocs}
                  onCheckedChange={setRagEnabled}
                />
              </div>
              {!hasDocs && (
                <p className="text-[11px] text-muted-foreground">
                  Upload a document to enable retrieval.
                </p>
              )}
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Active model</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1.5">
            {activeModel ? (
              <>
                <p className="truncate text-sm font-medium">{activeModel.id}</p>
                <div className="flex flex-wrap gap-1.5">
                  {activeModel.params && (
                    <Badge variant="muted">{activeModel.params}</Badge>
                  )}
                  {activeModel.quant && (
                    <Badge variant="muted">{activeModel.quant}</Badge>
                  )}
                  <Badge variant="success">{activeModel.status}</Badge>
                </div>
              </>
            ) : (
              <p className="text-xs text-muted-foreground">
                No active model selected.
              </p>
            )}
            <p className="pt-1 text-[11px] text-muted-foreground">
              {loadedCount} loaded · {models?.length ?? 0} registered
            </p>
          </CardContent>
        </Card>

        <TelemetryDashboard compact />
      </div>
    </div>
  );
}
