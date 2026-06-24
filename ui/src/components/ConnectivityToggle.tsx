import { Cloud, CloudOff, Radar } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ConnectivityMode } from "@/types/api";

const MODES: {
  value: ConnectivityMode;
  label: string;
  icon: React.ReactNode;
}[] = [
  { value: "auto", label: "Auto", icon: <Radar className="h-3.5 w-3.5" /> },
  { value: "online", label: "Online", icon: <Cloud className="h-3.5 w-3.5" /> },
  {
    value: "offline",
    label: "Offline",
    icon: <CloudOff className="h-3.5 w-3.5" />,
  },
];

export function ConnectivityToggle({
  value,
  onChange,
}: {
  value: ConnectivityMode;
  onChange: (mode: ConnectivityMode) => void;
}) {
  return (
    <div
      role="radiogroup"
      aria-label="Connectivity mode"
      className="inline-flex rounded-lg border border-border bg-muted p-0.5"
    >
      {MODES.map((m) => (
        <button
          key={m.value}
          type="button"
          role="radio"
          aria-checked={value === m.value}
          onClick={() => onChange(m.value)}
          className={cn(
            "flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            value === m.value
              ? "bg-background text-foreground shadow"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {m.icon}
          {m.label}
        </button>
      ))}
    </div>
  );
}
