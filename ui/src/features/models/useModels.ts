import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { modelsApi } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import { ApiError } from "@/lib/http";
import type { ModelInfo } from "@/types/api";

export function useModels() {
  return useQuery({
    queryKey: queryKeys.models,
    queryFn: async () => {
      try {
        return await modelsApi.list();
      } catch (err) {
        if (err instanceof ApiError && err.isNotFound) return [];
        throw err;
      }
    },
  });
}

export function useActiveModel(): ModelInfo | undefined {
  const { data } = useModels();
  return data?.find((m) => m.is_active);
}

export function useSelectModel() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (model_id: string) => modelsApi.select(model_id),
    onMutate: async (model_id) => {
      await qc.cancelQueries({ queryKey: queryKeys.models });
      const prev = qc.getQueryData<ModelInfo[]>(queryKeys.models);
      if (prev) {
        qc.setQueryData<ModelInfo[]>(
          queryKeys.models,
          prev.map((m) => ({ ...m, is_active: m.id === model_id })),
        );
      }
      return { prev };
    },
    onError: (_err, _id, ctx) => {
      // 409 (missing+offline) and other failures revert to prior active model.
      if (ctx?.prev) qc.setQueryData(queryKeys.models, ctx.prev);
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.models });
    },
  });
}

export function useDownloadModel() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => modelsApi.download(id),
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.models });
    },
  });
}
