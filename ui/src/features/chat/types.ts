import type { Citation, Role, Usage } from "@/types/api";

export type MessageStatus =
  | "complete"
  | "streaming"
  | "pending"
  | "error"
  | "cancelled";

export interface ChatUiMessage {
  id: string;
  role: Role;
  content: string;
  status: MessageStatus;
  usage?: Usage;
  citations?: Citation[];
  error?: string;
}
