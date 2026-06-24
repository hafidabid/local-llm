import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { documentsApi } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import { ApiError } from "@/lib/http";
import type { DocumentRecord } from "@/types/api";

export function useDocuments() {
  return useQuery({
    queryKey: queryKeys.documents,
    queryFn: async () => {
      try {
        return await documentsApi.list();
      } catch (err) {
        // Document endpoints may not exist yet -> treat as empty list.
        if (err instanceof ApiError && (err.isNotFound || err.status === 0)) {
          return [] as DocumentRecord[];
        }
        throw err;
      }
    },
    refetchInterval: (query) => {
      const data = query.state.data as DocumentRecord[] | undefined;
      const processing = data?.some(
        (d) => d.status === "processing" || d.status === "uploading",
      );
      return processing ? 2500 : false;
    },
  });
}

export function useDeleteDocument() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => documentsApi.remove(id),
    onMutate: async (id) => {
      await qc.cancelQueries({ queryKey: queryKeys.documents });
      const prev = qc.getQueryData<DocumentRecord[]>(queryKeys.documents);
      if (prev) {
        qc.setQueryData<DocumentRecord[]>(
          queryKeys.documents,
          prev.filter((d) => d.id !== id),
        );
      }
      return { prev };
    },
    onError: (_e, _v, ctx) => {
      if (ctx?.prev) qc.setQueryData(queryKeys.documents, ctx.prev);
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.documents });
    },
  });
}
