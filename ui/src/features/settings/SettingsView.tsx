import { useEffect, useState } from "react";
import { Plus, Save, Settings as SettingsIcon, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/StateViews";
import { ConnectivityToggle } from "@/components/ConnectivityToggle";
import { DEFAULT_SETTINGS, type AppSettings, type McpServer } from "@/types/api";
import { useSettings, useUpdateSettings, isOnlineMode } from "./useSettings";

export function SettingsView() {
  const { data, isLoading, isError, refetch } = useSettings();
  const update = useUpdateSettings();

  const [form, setForm] = useState<AppSettings>(DEFAULT_SETTINGS);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (data) {
      setForm(data);
      setDirty(false);
    }
  }, [data]);

  const patch = (p: Partial<AppSettings>) => {
    setForm((f) => ({ ...f, ...p }));
    setDirty(true);
  };

  const online = isOnlineMode(form);

  const save = async () => {
    try {
      await update.mutateAsync(form);
      toast.success("Settings saved");
      setDirty(false);
    } catch (err) {
      toast.error("Couldn't save settings", {
        description:
          err instanceof Error ? err.message : "The backend may be unreachable.",
      });
      // Keep edits in the form for retry (do not reset).
    }
  };

  const addMcp = () =>
    patch({
      mcp_servers: [...form.mcp_servers, { name: "", url: "", enabled: true }],
    });
  const updateMcp = (i: number, p: Partial<McpServer>) =>
    patch({
      mcp_servers: form.mcp_servers.map((s, idx) =>
        idx === i ? { ...s, ...p } : s,
      ),
    });
  const removeMcp = (i: number) =>
    patch({ mcp_servers: form.mcp_servers.filter((_, idx) => idx !== i) });

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between gap-2 border-b border-border px-4 py-2.5">
        <div className="flex items-center gap-2">
          <SettingsIcon className="h-4 w-4 text-primary" />
          <h1 className="text-sm font-semibold">Settings</h1>
        </div>
        <Button onClick={save} disabled={!dirty || update.isPending} size="sm">
          <Save className="h-3.5 w-3.5" />
          {update.isPending ? "Saving…" : "Save changes"}
        </Button>
      </header>

      <div className="scrollbar-thin flex-1 overflow-y-auto p-4">
        <div className="mx-auto max-w-2xl space-y-5">
          {isLoading ? (
            <>
              {[0, 1, 2].map((i) => (
                <Skeleton key={i} className="h-40 w-full" />
              ))}
            </>
          ) : isError ? (
            <ErrorState
              title="Couldn't load settings"
              description="The settings store may be unreachable."
              onRetry={() => void refetch()}
            />
          ) : (
            <>
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Connectivity</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <ConnectivityToggle
                    value={form.connectivity_mode}
                    onChange={(connectivity_mode) => patch({ connectivity_mode })}
                  />
                  <p className="text-xs text-muted-foreground">
                    Offline disables web search, MCP and model downloads. Auto
                    probes connectivity and degrades gracefully.
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Inference</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <Label>Default temperature</Label>
                      <span className="font-mono text-sm">
                        {form.default_temperature.toFixed(2)}
                      </span>
                    </div>
                    <Slider
                      value={[form.default_temperature]}
                      min={0}
                      max={2}
                      step={0.05}
                      onValueChange={([v]) =>
                        patch({ default_temperature: v })
                      }
                      aria-label="Default temperature"
                    />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Search</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="space-y-1.5">
                    <Label htmlFor="provider">Provider</Label>
                    <Input
                      id="provider"
                      value={form.search_provider}
                      onChange={(e) =>
                        patch({ search_provider: e.target.value })
                      }
                      placeholder="duckduckgo"
                    />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="apikey">
                      {form.search_provider} API key
                    </Label>
                    <Input
                      id="apikey"
                      type="password"
                      disabled={!online}
                      value={
                        form.search_api_keys?.[form.search_provider] ?? ""
                      }
                      onChange={(e) =>
                        patch({
                          search_api_keys: {
                            ...form.search_api_keys,
                            [form.search_provider]: e.target.value,
                          },
                        })
                      }
                      placeholder={
                        online ? "Optional API key" : "Online mode required"
                      }
                    />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex-row items-center justify-between space-y-0">
                  <CardTitle className="text-sm">MCP servers</CardTitle>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={addMcp}
                    disabled={!online}
                  >
                    <Plus className="h-3.5 w-3.5" /> Add
                  </Button>
                </CardHeader>
                <CardContent className="space-y-2">
                  {form.mcp_servers.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      No MCP servers configured.
                      {!online && " Switch to online mode to add servers."}
                    </p>
                  ) : (
                    form.mcp_servers.map((s, i) => (
                      <div key={i} className="flex items-center gap-2">
                        <Input
                          value={s.name}
                          onChange={(e) => updateMcp(i, { name: e.target.value })}
                          placeholder="name"
                          className="w-32"
                          disabled={!online}
                        />
                        <Input
                          value={s.url}
                          onChange={(e) => updateMcp(i, { url: e.target.value })}
                          placeholder="https://server/mcp"
                          disabled={!online}
                        />
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          onClick={() => removeMcp(i)}
                          aria-label="Remove MCP server"
                        >
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
