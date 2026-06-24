import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { conversationsApi } from "@/lib/api";
import { queryKeys } from "@/lib/queryKeys";
import { ApiError } from "@/lib/http";
import type { Conversation, ConversationDetail } from "@/types/api";

export function useConversations() {
  return useQuery({
    queryKey: queryKeys.conversations,
    queryFn: async () => {
      try {
        return await conversationsApi.list();
      } catch (err) {
        if (err instanceof ApiError && err.isNotFound) return [];
        throw err;
      }
    },
  });
}

export function useConversation(id: string | null) {
  return useQuery({
    queryKey: id ? queryKeys.conversation(id) : ["conversations", "none"],
    enabled: !!id,
    queryFn: async (): Promise<ConversationDetail | null> => {
      if (!id) return null;
      try {
        return await conversationsApi.get(id);
      } catch (err) {
        if (err instanceof ApiError && err.isNotFound) return null;
        throw err;
      }
    },
  });
}

export function useCreateConversation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { title?: string; model_id?: string }) =>
      conversationsApi.create(body),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.conversations });
    },
  });
}

export function useRenameConversation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) =>
      conversationsApi.rename(id, title),
    onMutate: async ({ id, title }) => {
      await qc.cancelQueries({ queryKey: queryKeys.conversations });
      const prev = qc.getQueryData<Conversation[]>(queryKeys.conversations);
      if (prev) {
        qc.setQueryData<Conversation[]>(
          queryKeys.conversations,
          prev.map((c) => (c.id === id ? { ...c, title } : c)),
        );
      }
      return { prev };
    },
    onError: (_e, _v, ctx) => {
      if (ctx?.prev) qc.setQueryData(queryKeys.conversations, ctx.prev);
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.conversations });
    },
  });
}

export function useDeleteConversation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => conversationsApi.remove(id),
    onMutate: async (id) => {
      await qc.cancelQueries({ queryKey: queryKeys.conversations });
      const prev = qc.getQueryData<Conversation[]>(queryKeys.conversations);
      if (prev) {
        qc.setQueryData<Conversation[]>(
          queryKeys.conversations,
          prev.filter((c) => c.id !== id),
        );
      }
      return { prev };
    },
    onError: (_e, _v, ctx) => {
      if (ctx?.prev) qc.setQueryData(queryKeys.conversations, ctx.prev);
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.conversations });
    },
  });
}
