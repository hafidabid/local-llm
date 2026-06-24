import { create } from "zustand";
import type { MetricsConnState } from "@/lib/wsMetrics";
import type { SystemMetrics, Usage } from "@/types/api";

const MAX_SAMPLES = 60;

export interface MetricSample {
  t: number;
  cpu: number | null;
  ram: number | null;
  gpu: number | null;
}

interface MetricsState {
  connState: MetricsConnState;
  latest: SystemMetrics | null;
  history: MetricSample[];
  lastUsage: Usage | null;
  tpsHistory: number[];
  setConnState: (s: MetricsConnState) => void;
  pushSample: (m: SystemMetrics) => void;
  recordUsage: (u: Usage) => void;
  reset: () => void;
}

function gpuPct(m: SystemMetrics): number | null {
  const { active_mem, total_mem } = m.gpu;
  if (active_mem == null || total_mem == null || total_mem === 0) return null;
  return (active_mem / total_mem) * 100;
}

export const useMetricsStore = create<MetricsState>((set) => ({
  connState: "closed",
  latest: null,
  history: [],
  lastUsage: null,
  tpsHistory: [],
  setConnState: (connState) => set({ connState }),
  pushSample: (m) =>
    set((state) => {
      const sample: MetricSample = {
        t: Date.now(),
        cpu: m.cpu_pct,
        ram: m.ram?.pct ?? null,
        gpu: gpuPct(m),
      };
      const history = [...state.history, sample].slice(-MAX_SAMPLES);
      return { latest: m, history };
    }),
  recordUsage: (u) =>
    set((state) => ({
      lastUsage: u,
      tpsHistory: [...state.tpsHistory, u.tokens_per_second].slice(-MAX_SAMPLES),
    })),
  reset: () => set({ latest: null, history: [], lastUsage: null, tpsHistory: [] }),
}));
