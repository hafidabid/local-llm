export const queryKeys = {
  models: ["models"] as const,
  conversations: ["conversations"] as const,
  conversation: (id: string) => ["conversations", id] as const,
  documents: ["documents"] as const,
  document: (id: string) => ["documents", id] as const,
  settings: ["settings"] as const,
  metrics: ["metrics", "snapshot"] as const,
  search: (body: unknown) => ["search", body] as const,
};
