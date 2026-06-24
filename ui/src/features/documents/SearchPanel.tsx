import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { AlertTriangle, Globe, Search as SearchIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { EmptyState } from "@/components/StateViews";
import { searchApi } from "@/lib/api";
import { ApiError } from "@/lib/http";
import { isOnlineMode, useSettings } from "@/features/settings/useSettings";
import type { SearchResponse, SearchSource } from "@/types/api";

export function SearchPanel() {
  const { data: settings } = useSettings();
  const online = isOnlineMode(settings);

  const [query, setQuery] = useState("");
  const [useWeb, setUseWeb] = useState(false);
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [errored, setErrored] = useState<string | null>(null);

  const search = useMutation({
    mutationFn: () => {
      const sources: SearchSource[] = ["documents"];
      if (useWeb && online) sources.push("web");
      return searchApi.search({ query: query.trim(), sources, top_k: 8 });
    },
    onSuccess: (data) => {
      setResult(data);
      setErrored(null);
    },
    onError: (err) => {
      // Keep previously shown results; surface a clear reason.
      setErrored(
        err instanceof ApiError && err.isNotFound
          ? "Search isn't available yet on the backend."
          : err instanceof Error
            ? err.message
            : "Search failed.",
      );
    },
  });

  const run = () => {
    if (!query.trim()) return;
    search.mutate();
  };

  return (
    <Card>
      <CardContent className="space-y-3 p-4">
        <div className="flex items-center gap-2">
          <div className="relative flex-1">
            <SearchIcon className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && run()}
              placeholder="Search documents…"
              aria-label="Search query"
              className="pl-8"
            />
          </div>
          <Button onClick={run} disabled={!query.trim() || search.isPending}>
            {search.isPending ? "Searching…" : "Search"}
          </Button>
        </div>

        <div className="flex items-center gap-2">
          <Switch
            id="web-source"
            checked={useWeb && online}
            disabled={!online}
            onCheckedChange={setUseWeb}
          />
          <Label
            htmlFor="web-source"
            className="flex items-center gap-1 text-xs text-muted-foreground"
          >
            <Globe className="h-3.5 w-3.5" />
            Include web search
            {!online && (
              <span className="ml-1 text-[11px]">(requires online mode)</span>
            )}
          </Label>
        </div>

        {errored && (
          <div className="flex items-center gap-2 rounded-md bg-warning/10 px-3 py-2 text-xs text-warning">
            <AlertTriangle className="h-3.5 w-3.5" />
            {errored}
          </div>
        )}

        {result?.warnings?.map((w, i) => (
          <div
            key={i}
            className="flex items-center gap-2 rounded-md bg-warning/10 px-3 py-2 text-xs text-warning"
          >
            <AlertTriangle className="h-3.5 w-3.5" />
            {w}
          </div>
        ))}

        {result && result.results.length === 0 && (
          <EmptyState
            icon={<SearchIcon className="h-5 w-5" />}
            title="No results"
            description="Try a different query or upload more documents."
          />
        )}

        {result && result.results.length > 0 && (
          <ul className="space-y-2">
            {result.results.map((r, i) => (
              <li
                key={`${r.title}-${i}`}
                className="rounded-md border border-border bg-muted/30 p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="truncate text-sm font-medium">{r.title}</p>
                  <Badge variant="muted">{r.source}</Badge>
                </div>
                <p className="mt-1 line-clamp-3 text-xs text-muted-foreground">
                  {r.snippet}
                </p>
                <div className="mt-1.5 flex items-center justify-between text-[11px] text-muted-foreground">
                  {r.citation && <span className="truncate">{r.citation}</span>}
                  <span className="font-mono">score {r.score.toFixed(2)}</span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
