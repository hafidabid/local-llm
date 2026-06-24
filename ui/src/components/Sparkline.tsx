import { useMemo } from "react";
import { cn } from "@/lib/utils";

/**
 * Lightweight inline SVG sparkline. Values are plotted left→right;
 * `max` bounds the y-axis (default 100 for percentages).
 */
export function Sparkline({
  values,
  max = 100,
  className,
  strokeClassName = "stroke-primary",
  fillClassName = "fill-primary/10",
  height = 48,
  width = 220,
}: {
  values: Array<number | null>;
  max?: number;
  className?: string;
  strokeClassName?: string;
  fillClassName?: string;
  height?: number;
  width?: number;
}) {
  const { line, area } = useMemo(() => {
    const points = values.map((v) => (v == null ? 0 : v));
    if (points.length === 0) return { line: "", area: "" };
    const n = points.length;
    const step = n > 1 ? width / (n - 1) : width;
    const norm = (v: number) =>
      height - Math.max(0, Math.min(1, v / max)) * height;
    const coords = points.map((v, i) => [i * step, norm(v)] as const);
    const line = coords
      .map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`)
      .join(" ");
    const area =
      `M0,${height} ` +
      coords.map(([x, y]) => `L${x.toFixed(1)},${y.toFixed(1)}`).join(" ") +
      ` L${width},${height} Z`;
    return { line, area };
  }, [values, max, height, width]);

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      className={cn("h-12 w-full", className)}
      aria-hidden="true"
    >
      {area && <path d={area} className={cn(fillClassName, "stroke-none")} />}
      {line && (
        <path
          d={line}
          className={cn(strokeClassName, "fill-none")}
          strokeWidth={1.75}
          strokeLinejoin="round"
          strokeLinecap="round"
          vectorEffect="non-scaling-stroke"
        />
      )}
    </svg>
  );
}
