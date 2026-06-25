/**
 * Typed API client. Mirrors the shared-brief surface. All endpoints are
 * relative; missing endpoints (404) and network failures throw ApiError and
 * are handled gracefully by the consuming hooks.
 */
import { http } from "./http";
import type {
  AppSettings,
  Conversation,
  ConversationDetail,
  DocumentRecord,
  ModelInfo,
  ModelListResponse,
  SearchRequestBody,
  SearchResponse,
  SystemMetrics,
} from "@/types/api";

// --- Models ----------------------------------------------------------------

export const modelsApi = {
  // GET /api/models returns { models, active_model_id, online } — unwrap to the
  // array the UI works with (tolerate a bare array for forward-compat).
  list: async (): Promise<ModelInfo[]> => {
    const res = await http.get<ModelListResponse | ModelInfo[]>("/api/models");
    return Array.isArray(res) ? res : res?.models ?? [];
  },
  select: (model_id: string) =>
    http.post<ModelInfo>("/api/models/select", { model_id }),
  download: (id: string) =>
    http.post<{ status?: string; warning?: string }>(
      `/api/models/${encodeURIComponent(id)}/download`,
    ),
};

// --- Conversations ---------------------------------------------------------

export const conversationsApi = {
  list: () => http.get<Conversation[]>("/api/conversations"),
  get: (id: string) =>
    http.get<ConversationDetail>(`/api/conversations/${encodeURIComponent(id)}`),
  create: (body: { title?: string; model_id?: string }) =>
    http.post<Conversation>("/api/conversations", body),
  rename: (id: string, title: string) =>
    http.patch<Conversation>(`/api/conversations/${encodeURIComponent(id)}`, {
      title,
    }),
  remove: (id: string) =>
    http.delete<void>(`/api/conversations/${encodeURIComponent(id)}`),
};

// --- System metrics --------------------------------------------------------

export const metricsApi = {
  snapshot: () => http.get<SystemMetrics>("/api/system/metrics"),
};

// --- Documents & search ----------------------------------------------------

export const documentsApi = {
  list: () => http.get<DocumentRecord[]>("/api/documents"),
  get: (id: string) =>
    http.get<DocumentRecord>(`/api/documents/${encodeURIComponent(id)}`),
  remove: (id: string) =>
    http.delete<void>(`/api/documents/${encodeURIComponent(id)}`),
  upload: (file: File, onProgress?: (pct: number) => void) =>
    uploadWithProgress(file, onProgress),
};

export const searchApi = {
  search: (body: SearchRequestBody) =>
    http.post<SearchResponse>("/api/search", body),
};

// --- Settings --------------------------------------------------------------

export const settingsApi = {
  get: () => http.get<Partial<AppSettings>>("/api/settings"),
  update: (patch: Partial<AppSettings>) =>
    http.put<Partial<AppSettings>>("/api/settings", patch),
};

// --- Upload with progress (XHR for upload progress events) -----------------

function uploadWithProgress(
  file: File,
  onProgress?: (pct: number) => void,
): Promise<DocumentRecord> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    form.append("file", file);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/documents");
    xhr.upload.addEventListener("progress", (e) => {
      if (e.lengthComputable && onProgress) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    });
    xhr.addEventListener("load", () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as DocumentRecord);
        } catch {
          reject(new Error("Malformed upload response"));
        }
      } else {
        let detail = `Upload failed (${xhr.status})`;
        try {
          const parsed = JSON.parse(xhr.responseText);
          if (parsed?.detail) detail = parsed.detail;
        } catch {
          /* keep default */
        }
        reject(new Error(detail));
      }
    });
    xhr.addEventListener("error", () =>
      reject(new Error("Network error during upload")),
    );
    xhr.send(form);
  });
}
