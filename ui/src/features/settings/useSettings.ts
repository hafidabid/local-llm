import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { settingsApi } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import { DEFAULT_SETTINGS, type AppSettings } from "@/types/api";
import { ApiError } from "@/lib/http";

function mergeSettings(partial?: Partial<AppSettings> | null): AppSettings {
  return { ...DEFAULT_SETTINGS, ...(partial ?? {}) };
}

export function useSettings() {
  return useQuery({
    queryKey: queryKeys.settings,
    queryFn: async () => {
      try {
        return mergeSettings(await settingsApi.get());
      } catch (err) {
        // Settings endpoint may not exist yet -> fall back to defaults so the
        // app stays usable, but surface real failures to the caller.
        if (err instanceof ApiError && err.isNotFound) return DEFAULT_SETTINGS;
        throw err;
      }
    },
    staleTime: 30_000,
  });
}

export function useUpdateSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (patch: Partial<AppSettings>) => settingsApi.update(patch),
    onMutate: async (patch) => {
      await qc.cancelQueries({ queryKey: queryKeys.settings });
      const prev = qc.getQueryData<AppSettings>(queryKeys.settings);
      if (prev) {
        qc.setQueryData<AppSettings>(queryKeys.settings, { ...prev, ...patch });
      }
      return { prev };
    },
    onError: (_err, _patch, ctx) => {
      if (ctx?.prev) qc.setQueryData(queryKeys.settings, ctx.prev);
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.settings });
    },
  });
}

/** Effective connectivity: "auto" is treated as online-capable in the UI. */
export function isOnlineMode(settings?: AppSettings): boolean {
  if (!settings) return true;
  return settings.connectivity_mode !== "offline";
}
