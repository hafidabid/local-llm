/**
 * Typed mirror of the shared-brief API/WS contract.
 * This file is the ONLY place coupled to backend shapes.
 * See scratchpad/shared-brief.md (single source of truth).
 */

// ---------------------------------------------------------------------------
// Chat / messages
// ---------------------------------------------------------------------------

export type Role = "system" | "user" | "assistant";

export interface ChatMessage {
  role: Role;
  content: string;
}

export interface Usage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  tokens_per_second: number;
  latency_seconds: number;
}

export interface Citation {
  document_id?: string;
  title?: string;
  snippet?: string;
  source?: string;
  ordinal?: number;
}

/** Outgoing chat request body (HTTP /api/chat and WS /ws/chat). */
export interface ChatRequestBody {
  messages: ChatMessage[];
  model?: string;
  temperature?: number;
  max_tokens?: number;
  use_rag?: boolean;
  document_ids?: string[];
  conversation_id?: string;
}

// ---------------------------------------------------------------------------
// WS /ws/chat structured events
// ---------------------------------------------------------------------------

export interface WsChatStart {
  type: "start";
  model: string;
  temperature: number;
}
export interface WsChatToken {
  type: "token";
  text: string;
}
export interface WsChatDone {
  type: "done";
  latency_seconds: number;
  usage: Usage;
  citations?: Citation[];
}
export interface WsChatError {
  type: "error";
  message: string;
}
export type WsChatEvent = WsChatStart | WsChatToken | WsChatDone | WsChatError;

// ---------------------------------------------------------------------------
// Models
// ---------------------------------------------------------------------------

export type ModelStatus = "loaded" | "downloaded" | "available" | "missing";

export interface ModelInfo {
  id: string;
  status: ModelStatus;
  repo_id?: string;
  params?: string;
  quant?: string;
  size_bytes?: number;
  context_length?: number;
  is_active?: boolean;
  role?: "chat" | "embedding";
  slug?: string;
  default?: boolean;
}

/** GET /api/models returns this envelope, not a bare array. */
export interface ModelListResponse {
  models: ModelInfo[];
  active_model_id?: string | null;
  online?: boolean;
}

// ---------------------------------------------------------------------------
// System metrics  (GET /api/system/metrics, WS /ws/metrics)
// ---------------------------------------------------------------------------

export interface RamMetrics {
  used: number | null;
  total: number | null;
  pct: number | null;
}
export interface GpuMetrics {
  active_mem: number | null;
  peak_mem: number | null;
  cache_mem: number | null;
  total_mem: number | null;
}
export interface SystemMetrics {
  cpu_pct: number | null;
  ram: RamMetrics;
  gpu: GpuMetrics;
  active_model?: string | null;
  loaded_models?: string[];
  uptime_s?: number;
  gpu_note?: string;
}

// ---------------------------------------------------------------------------
// Conversations
// ---------------------------------------------------------------------------

export interface Conversation {
  id: string;
  title: string;
  model_id?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface StoredMessage {
  id: string;
  conversation_id: string;
  role: Role;
  content: string;
  token_count?: number;
  created_at?: string;
  metadata?: Record<string, unknown> | null;
}

export interface ConversationDetail extends Conversation {
  messages: StoredMessage[];
}

// ---------------------------------------------------------------------------
// Documents & search
// ---------------------------------------------------------------------------

export type DocumentStatus =
  | "uploading"
  | "processing"
  | "ready"
  | "error"
  | string;

export interface DocumentRecord {
  id: string;
  filename: string;
  mime_type?: string;
  byte_size?: number;
  status: DocumentStatus;
  page_count?: number | null;
  created_at?: string;
}

export type SearchSource = "documents" | "web";

export interface SearchResultItem {
  source: string;
  title: string;
  snippet: string;
  score: number;
  citation?: string;
}

export interface SearchResponse {
  results: SearchResultItem[];
  used_web: boolean;
  warnings: string[];
}

export interface SearchRequestBody {
  query: string;
  sources: SearchSource[];
  top_k: number;
}

// ---------------------------------------------------------------------------
// Settings
// ---------------------------------------------------------------------------

export type ConnectivityMode = "auto" | "online" | "offline";

export interface McpServer {
  name: string;
  url: string;
  enabled?: boolean;
}

export interface AppSettings {
  connectivity_mode: ConnectivityMode;
  active_model_id?: string | null;
  default_temperature: number;
  search_provider: string;
  search_api_keys?: Record<string, string>;
  mcp_servers: McpServer[];
  rag_enabled?: boolean;
  embedding_model_id?: string | null;
}

export const DEFAULT_SETTINGS: AppSettings = {
  connectivity_mode: "auto",
  active_model_id: null,
  default_temperature: 0.7,
  search_provider: "duckduckgo",
  search_api_keys: {},
  mcp_servers: [],
  rag_enabled: false,
  embedding_model_id: null,
};
