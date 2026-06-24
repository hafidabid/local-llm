import { useEffect } from "react";
import { MetricsClient } from "@/lib/wsMetrics";
import { metricsApi } from "@/lib/api";
import { useMetricsStore } from "@/store/metricsStore";

/**
 * Mount once (in the app shell) to keep the metrics store live for the whole
 * session. WS primary, polling fallback.
 */
export function useLiveMetrics() {
  const setConnState = useMetricsStore((s) => s.setConnState);
  const pushSample = useMetricsStore((s) => s.pushSample);

  useEffect(() => {
    const client = new MetricsClient({
      onSample: pushSample,
      onState: setConnState,
      poll: () => metricsApi.snapshot(),
    });
    client.start();
    return () => client.stop();
  }, [pushSample, setConnState]);
}
