## Why

The backend exposes a rich local-LLM platform (multi-model inference, telemetry, conversations, documents/RAG, search) but the only UI is a throwaway placeholder HTML page at `/`. Users have no usable way to chat, manage models, watch device usage, work with documents, or configure connectivity. This change delivers a polished, modern web frontend that consumes the agreed cross-change API/WS contract and replaces the placeholder.

## What Changes

- Add a React + Vite + TypeScript + Tailwind + shadcn/ui application in `ui/`.
- Build a streaming chat experience: live token streaming, markdown + syntax-highlighted code, conversation sidebar/history, temperature control, online/offline mode toggle, optimistic UI and skeleton loading states.
- Build a model panel: list models with status (loaded/downloaded/available/missing), select/switch the active model, and trigger downloads (online only).
- Build a live device-usage dashboard: CPU/RAM/GPU memory plus tokens-in/out, tokens/sec, and latency, driven by `WS /ws/metrics` and per-response `usage`.
- Build a document panel: drag-drop upload (pdf/docx/pptx/md), list/delete documents, toggle RAG, and show citations + web/document search results.
- Build a settings panel: connectivity mode, search provider/keys, MCP servers, default temperature, persisted via `/api/settings`.
- Add a Vite dev proxy forwarding `/api`, `/v1`, and `/ws*` to FastAPI at `127.0.0.1:8000`.
- **BREAKING** (UI route only): production `vite build` output is served as static assets by FastAPI, replacing the placeholder HTML `GET /` route. No backend API contracts change.
- Emphasize motion/micro-interactions, dark/light theming, accessibility (keyboard, focus, ARIA, reduced-motion), and responsiveness.

This change CONSUMES contracts owned by the other four changes (multi-model-backend, sqlite-persistence, device-token-telemetry, document-rag-search). It does not define or modify any backend endpoint shapes.

## Capabilities

### New Capabilities
- `app-shell`: Vite/React/TS scaffold, Tailwind + shadcn/ui setup, app layout (sidebar + main + right inspector), dark/light theming, global online/offline mode toggle, settings panel, dev proxy config, and production static serving by FastAPI.
- `chat-ui`: Streaming chat with markdown/code highlighting, conversation sidebar/history (create/rename/delete), message persistence, and temperature control.
- `model-dashboard`: Model list with status and select/switch/download actions, plus the live device-usage and token-metrics dashboard.
- `document-ui`: Drag-drop document upload, document list/delete, RAG toggle, and citation + search-result display.

### Modified Capabilities
<!-- None. No existing OpenSpec specs; backend API contracts are unchanged. -->

## Impact

- New directory `ui/` (React app), build config, and dependencies (React, Vite, TypeScript, Tailwind, shadcn/ui, TanStack Query, Zustand, framer-motion, a markdown renderer + syntax highlighter).
- Backend `GET /` route in `app/controllers.py` and static mounting in `app/main.py` change from placeholder HTML to serving the built `ui/dist` assets (replaces placeholder; depends on the build artifact existing).
- Consumes existing/agreed endpoints only: `/v1/chat/completions`, `/v1/models`, `/api/chat`, `/api/models*`, `/api/system/metrics`, `/api/conversations*`, `/api/documents*`, `/api/search`, `/api/settings`, `WS /ws/chat`, `WS /ws/metrics`.
- Depends on the other four changes shipping their endpoints; until then the UI degrades gracefully against missing endpoints.
