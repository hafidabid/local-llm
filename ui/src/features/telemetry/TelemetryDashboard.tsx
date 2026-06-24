import { Activity, Cpu, Gauge, HardDrive, Timer, Zap } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Sparkline } from "@/components/Sparkline";
import { EmptyState } from "@/components/StateViews";
import {
  cn,
  formatBytes,
  formatDuration,
  formatNumber,
  formatPct,
} from "@/lib/utils";
import { useMetricsStore, type MetricSample } from "@/store/metricsStore";

function MetricCard({
  icon,
  label,
  value,
  series,
  max,
  accent = "stroke-primary",
  fill = "fill-primary/10",
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  series: Array<number | null>;
  max?: number;
  accent?: string;
  fill?: string;
}) {
  return (
    <Card>
      <CardContent className="p-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
            {icon}
            {label}
          </div>
          <span className="font-mono text-sm font-semibold">{value}</span>
        </div>
        <div className="mt-2">
          <Sparkline
            values={series}
            max={max}
            strokeClassName={accent}
            fillClassName={fill}
          />
        </div>
      </CardContent>
    </Card>
  );
}

export function TelemetryDashboard({ compact = false }: { compact?: boolean }) {
  const connState = useMetricsStore((s) => s.connState);
  const latest = useMetricsStore((s) => s.latest);
  const history = useMetricsStore((s) => s.history);
  const lastUsage = useMetricsStore((s) => s.lastUsage);
  const tpsHistory = useMetricsStore((s) => s.tpsHistory);

  const pick = (k: keyof MetricSample) => history.map((h) => h[k] as number | null);
  const noData = !latest && history.length === 0;

  const stateBadge =
    connState === "open"
      ? { variant: "success" as const, label: "live" }
      : connState === "polling"
        ? { variant: "warning" as const, label: "polling" }
        : connState === "connecting"
          ? { variant: "muted" as const, label: "connecting" }
          : { variant: "muted" as const, label: "offline" };

  if (noData && connState === "closed") {
    return (
      <EmptyState
        icon={<Activity className="h-5 w-5" />}
        title="Metrics unavailable"
        description="Live device metrics couldn't be reached. They will appear once the backend telemetry is available."
      />
    );
  }

  const tpsMax = Math.max(10, ...tpsHistory.filter((n) => Number.isFinite(n)));

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="flex items-center gap-1.5 text-sm font-semibold">
          <Gauge className="h-4 w-4 text-primary" /> Device usage
        </h3>
        <Badge variant={stateBadge.variant}>
          <span
            className={cn(
              "mr-1 inline-block h-1.5 w-1.5 rounded-full",
              connState === "open"
                ? "bg-success"
                : connState === "polling"
                  ? "bg-warning"
                  : "bg-muted-foreground",
            )}
          />
          {stateBadge.label}
        </Badge>
      </div>

      <div className={cn("grid gap-3", compact ? "grid-cols-1" : "grid-cols-1")}>
        <MetricCard
          icon={<Cpu className="h-3.5 w-3.5" />}
          label="CPU"
          value={formatPct(latest?.cpu_pct)}
          series={pick("cpu")}
        />
        <MetricCard
          icon={<HardDrive className="h-3.5 w-3.5" />}
          label="RAM"
          value={
            latest?.ram?.used != null
              ? `${formatBytes(latest.ram.used)} (${formatPct(latest.ram.pct)})`
              : formatPct(latest?.ram?.pct)
          }
          series={pick("ram")}
          accent="stroke-success"
          fill="fill-success/10"
        />
        <MetricCard
          icon={<Zap className="h-3.5 w-3.5" />}
          label="GPU memory"
          value={
            latest?.gpu?.active_mem != null
              ? formatBytes(latest.gpu.active_mem)
              : "—"
          }
          series={pick("gpu")}
          accent="stroke-warning"
          fill="fill-warning/10"
        />
        <MetricCard
          icon={<Activity className="h-3.5 w-3.5" />}
          label="Throughput (tok/s)"
          value={
            lastUsage ? lastUsage.tokens_per_second.toFixed(1) : "—"
          }
          series={tpsHistory}
          max={tpsMax}
          accent="stroke-primary"
          fill="fill-primary/10"
        />
      </div>

      <Card>
        <CardContent className="grid grid-cols-2 gap-3 p-3 text-xs">
          <Stat label="Tokens in" value={lastUsage ? formatNumber(lastUsage.prompt_tokens) : "—"} />
          <Stat label="Tokens out" value={lastUsage ? formatNumber(lastUsage.completion_tokens) : "—"} />
          <Stat
            label="Tokens/sec"
            value={lastUsage ? lastUsage.tokens_per_second.toFixed(1) : "—"}
            icon={<Zap className="h-3 w-3" />}
          />
          <Stat
            label="Latency"
            value={lastUsage ? formatDuration(lastUsage.latency_seconds) : "—"}
            icon={<Timer className="h-3 w-3" />}
          />
        </CardContent>
      </Card>

      {latest?.active_model && (
        <p className="text-[11px] text-muted-foreground">
          Active model:{" "}
          <span className="font-medium text-foreground">
            {latest.active_model}
          </span>
          {latest.uptime_s != null && ` · up ${formatDuration(latest.uptime_s)}`}
        </p>
      )}
    </div>
  );
}

function Stat({
  label,
  value,
  icon,
}: {
  label: string;
  value: string;
  icon?: React.ReactNode;
}) {
  return (
    <div className="space-y-0.5">
      <p className="flex items-center gap-1 text-muted-foreground">
        {icon}
        {label}
      </p>
      <p className="font-mono text-sm font-semibold text-foreground">{value}</p>
    </div>
  );
}
