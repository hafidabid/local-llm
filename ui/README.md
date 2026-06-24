# Lumen — Local LLM Studio (frontend)

A polished React + Vite + TypeScript SPA for the local LLM platform. It consumes
the FastAPI backend's HTTP/WS contract (see `openspec/changes/react-chat-frontend`
and `scratchpad/shared-brief.md`) and provides chat, model management, a live
device-usage dashboard, document/RAG tooling, search, and settings.

## Stack

- Vite 5 + React 18 + TypeScript (strict)
- Tailwind CSS + shadcn/ui-style Radix primitives (owned in `src/components/ui`)
- TanStack Query (server state) + Zustand (ephemeral UI/stream/metrics state)
- framer-motion (motion, gated on `prefers-reduced-motion`)
- react-markdown + remark-gfm + rehype-sanitize + react-syntax-highlighter
- Vitest + React Testing Library (jsdom), mock WebSocket + fetch helpers

## Development

```bash
npm install
npm run dev          # Vite dev server (default http://localhost:5173)
```

The dev server proxies `/api`, `/v1`, `/health`, and `/ws*` (with WebSocket
upgrades) to the FastAPI backend at `http://127.0.0.1:8000` (see `vite.config.ts`).
Start the backend first so chat streaming and live metrics work end-to-end. All
URLs in code are relative, so the same code runs in dev and production.

## Build (production)

```bash
npm run build        # tsc typecheck + vite build -> ui/dist
npm run preview      # preview the production build locally
```

`npm run build` emits `ui/dist` (hashed JS/CSS + `index.html`). In production,
**FastAPI serves `ui/dist`** as static assets and falls back to `index.html` for
client routes, replacing the placeholder HTML route. That static-serving wiring
is a separate backend task and is intentionally not part of this frontend; a
missing `ui/dist` should be guarded so it never blocks backend startup.

## Tests

```bash
npm test             # vitest run (CI-safe; no backend required)
```

HTTP is stubbed with a small fetch router (`src/test/fetchMock.ts`) and the chat
and metrics sockets with a controllable mock WebSocket (`src/test/mockWebSocket.ts`),
so the suite runs deterministically without a live backend.

## Backend contract assumptions

This UI consumes (and does not define) these endpoints:

- Chat: `WS /ws/chat` (primary; `start`/`token`/`done`/`error`, `done.usage`),
  SSE fallback `POST /v1/chat/completions` (`stream:true`), `POST /api/chat`.
- Models: `GET /api/models`, `POST /api/models/select`,
  `POST /api/models/{id}/download`.
- Conversations: `GET/POST /api/conversations`, `GET/PATCH/DELETE /api/conversations/{id}`.
- Telemetry: `WS /ws/metrics`, `GET /api/system/metrics`, per-response `usage`.
- Documents/search: `POST/GET /api/documents`, `GET/DELETE /api/documents/{id}`,
  `POST /api/search`. (These may not exist yet — the UI degrades gracefully on
  404 / network errors with friendly empty/error states.)
- Settings: `GET/PUT /api/settings`.
