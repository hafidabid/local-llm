import { describe, expect, it } from "vitest";
import { cn, formatBytes, formatDuration, formatPct } from "./utils";

describe("utils", () => {
  it("merges class names and dedupes tailwind conflicts", () => {
    expect(cn("p-2", "p-4")).toBe("p-4");
    expect(cn("text-sm", false, "font-bold")).toBe("text-sm font-bold");
  });

  it("formats bytes", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(1024)).toBe("1 KB");
    expect(formatBytes(1024 * 1024)).toBe("1 MB");
    expect(formatBytes(null)).toBe("—");
  });

  it("formats percentages", () => {
    expect(formatPct(42.4)).toBe("42%");
    expect(formatPct(null)).toBe("—");
  });

  it("formats durations", () => {
    expect(formatDuration(0.25)).toBe("250 ms");
    expect(formatDuration(2.5)).toBe("2.5 s");
    expect(formatDuration(null)).toBe("—");
  });
});
