## Context

The platform already ships a FastAPI backend (Python 3.11, uvicorn, Apple MLX). Today the only UI is a placeholder HTML page served from `GET /` in `app/controllers.py`. The four sibling changes (multi-model-backend, sqlite-persistence, device-token-telemetry, document-rag-search) define a complete HTTP/WS API surface for inference, persistence, telemetry, documents, search, and settings. This change builds the frontend that consumes that surface.

Constraints:
- Mac / Apple Silicon only; the browser is just an HTTP/WS client, so no platform-specific frontend code.
- The backend must stay the single origin in production (one process, one port `127.0.0.1:8000`); the SPA is served as static assets by FastAPI.
- The UI must be fully usable offline (local inference, local docs, local search). Online-only features (web search, MCP, model download) must degrade gracefully with surfaced warnings, never hard-crash.
- Do not invent new backend endpoints; consume the exact shapes from the shared brief.

### Cross-change contracts

The API/WS contract this UI consumes is defined in `scratchpad/shared-brief.md` (the single source of truth). This change CONSUMES, and does not own, the following contracts:
- Models, select/switch/download, extended `/v1/models` status fields — owned by **multi-model-backend**.
- Conversations/messages CRUD, settings store, `/api/settings` — owned by **sqlite-persistence**.
- `/api/system/metrics`, `WS /ws/metrics`, per-response `usage` (prompt/completion/total tokens, tokens_per_second, latency_seconds) — owned by **device-token-telemetry**.
- Documents CRUD, `/api/search`, RAG chat flags (`use_rag`, `document_ids`), `citations`, connectivity mode, MCP/search providers — owned by **document-rag-search**.

Dependency ordering: this is change #5 and is the last to implement. It depends on the prior four shipping their endpoints. Until then the UI is built against the agreed shapes and degrades gracefully when an endpoint is missing or returns a warning.

## Goals / Non-Goals

**Goals:**
- A polished, modern, accessible SPA in `ui/` covering chat, models, telemetry, documents, search, and settings.
- Real-time streaming chat and a live metrics dashboard.
- One typed client layer that mirrors the shared-brief shapes; one place to change if a shape moves.
- Seamless dev experience (Vite proxy) and a single-origin production deploy (FastAPI serves `ui/dist`).
- Graceful offline/degraded behavior with clear, non-blocking warnings.

**Non-Goals:**
- Defining or modifying any backend endpoint, schema, or telemetry source (owned by sibling changes).
- Authentication / multi-user accounts (local single-user app).
- Server-side rendering, mobile-native apps, or cross-platform packaging.
- Implementing embeddings, search, MCP, or model logic in the frontend (backend concerns).
- Writing the actual frontend code in this change set (artifacts only; code lands during apply).

## Decisions

### D1: Scaffold — Vite + React + TypeScript in `ui/`
Use Vite (React + TS template) under `ui/`, kept separate from the Python app. Rationale: fastest dev HMR, first-class TS, trivial static build, and the de-facto standard for shadcn/ui. Alternatives: Next.js (rejected — SSR/server runtime is unnecessary for a single-origin local app and complicates FastAPI static serving); Create React App (rejected — unmaintained, slow).

### D2: Styling — Tailwind CSS + shadcn/ui
Tailwind for utility styling; shadcn/ui (Radix primitives, copied-in components) for accessible, themeable building blocks (dialog, sheet, tabs, slider, toast, dropdown, tooltip). Rationale: accessibility is built in via Radix, components are owned in-repo (no version lock), and theming maps cleanly to CSS variables. Alternatives: MUI/Chakra (rejected — heavier, harder to make "non-templated" and tasteful); hand-rolled components (rejected — accessibility cost).

### D3: Data fetching + state — TanStack Query + Zustand
TanStack Query owns all server state (models, conversations, documents, settings, metrics snapshot): caching, background refetch, optimistic updates, and invalidation. A small Zustand store owns ephemeral client state (active conversation id, draft input, theme, connectivity-mode UI, live-stream buffers, dashboard ring-buffers). Rationale: clean split keeps optimistic UI simple and avoids a heavyweight global store. Alternatives: Redux Toolkit (rejected — boilerplate for a small app); React Context only (rejected — re-render and caching pain for server state).

### D4: Streaming consumption — WebSocket `/ws/chat` (primary), SSE `/v1/chat/completions` (fallback)
Use `WS /ws/chat` as the primary streaming transport. It already emits structured `start`/`token`/`done`/`error` events, the `done` event carries the agreed `usage` object, and a persistent socket pairs naturally with the live metrics socket and supports cancellation cleanly. Keep the SSE path (`POST /v1/chat/completions` with `stream:true`) as a fallback / OpenAI-compatible mode and for environments where WS is blocked. Rationale: the WS contract is richer and already specified; SSE remains for compatibility. Alternative: SSE-only (rejected — loses bidirectional cancel and a uniform socket model).

### D5: Live metrics — WebSocket `/ws/metrics`
Subscribe to `WS /ws/metrics` for ~1/sec pushes of the metrics object; fall back to polling `GET /api/system/metrics` if the socket drops. Maintain a fixed-length ring buffer in the Zustand store to drive sparkline/trend charts (CPU/RAM/GPU, tokens/sec). Rationale: push is lower-latency and matches the contract; polling fallback guarantees data without the socket.

### D6: Routing + layout — three-zone shell
Use a client-side router with a persistent three-zone layout: left **sidebar** (conversation history + primary nav: Chat / Models / Documents / Settings), center **main** (active view), right **inspector** panel (context-sensitive: model status + live metrics during chat, citations/search results in document context). The inspector collapses on narrow viewports into a sheet/drawer. Rationale: keeps chat, live telemetry, and citations visible together without modal churn. Alternative: tabbed full-page views (rejected — loses the always-on dashboard/citation context).

### D7: Component library structure
Organize `ui/src/` as: `components/ui/` (shadcn primitives), `components/` (composed app components), `features/{chat,models,documents,settings,telemetry}/` (feature modules with their hooks + views), `lib/` (typed API client, WS clients, query keys, utils), `store/` (Zustand), `hooks/` (shared), `types/` (shared-brief mirror types). Rationale: feature-first modules keep cohesion; a single `lib/api` is the only place coupled to backend shapes.

### D8: Dev proxy
`vite.config.ts` proxies `/api`, `/v1`, and `/ws*` (with `ws: true`) to `http://127.0.0.1:8000`. Rationale: same-origin relative URLs in code work identically in dev and prod; no CORS, no env-specific base URLs. Alternative: hardcoded base URL + CORS (rejected — extra config, more failure modes).

### D9: Production build served by FastAPI
`vite build` emits `ui/dist`. FastAPI mounts `ui/dist/assets` as static and serves `index.html` for `GET /` and unknown non-API GET routes (SPA fallback), replacing the placeholder HTML. The mount is guarded so a missing `ui/dist` does not crash startup (log a warning, keep API up). Rationale: single origin, single process, simplest deploy. Alternative: separate static server (rejected — second process/port for a local app).

### D10: Markdown + code rendering
Render assistant markdown with `react-markdown` + `remark-gfm`; highlight code with `react-syntax-highlighter` (or Shiki) and provide a copy-to-clipboard affordance per code block. Sanitize output (rehype-sanitize) since model output is untrusted. Rationale: mature, accessible, the…-aware rendering; sanitization avoids injection from generated content.

### D11: Motion — framer-motion
Use framer-motion for entrance/exit transitions, layout animations (sidebar, inspector, list reordering), and micro-interactions, gated on `prefers-reduced-motion`. Rationale: declarative, accessible, well-supported. Alternative: CSS-only (rejected — harder to coordinate list/layout animations).

### D12: Theming — dark/light via CSS variables
shadcn/ui token scheme with CSS variables; `next-themes`-style provider persists choice (localStorage) and respects `prefers-color-scheme`. Rationale: matches shadcn theming, instant switch, no FOUC.

### D13: Accessibility
Radix primitives give focus management and ARIA. Add: full keyboard operation (send/cancel/new-chat shortcuts), visible focus rings, labeled controls, live-region announcements for streaming start/done and toasts, `prefers-reduced-motion` honored, and AA color contrast in both themes.

## Risks / Trade-offs

- **Backend endpoints not yet shipped (this is change #5)** → Build against shared-brief shapes; centralize them in `lib/api`; feature-flag/degrade views when an endpoint 404s or returns a warning so partial backends still render.
- **WS reconnection churn (chat + metrics sockets)** → Reconnect with backoff; metrics falls back to polling `/api/system/metrics`; chat surfaces a non-blocking "reconnecting" state and can resend.
- **Untrusted model output in markdown** → Sanitize rendered HTML (rehype-sanitize); never `dangerouslySetInnerHTML` raw model text.
- **Large uploads (pdf/pptx) blocking the UI** → Use multipart upload with progress, optimistic "processing" status, and poll `GET /api/documents/{id}` for parse/index completion.
- **`ui/dist` missing in production** → Guard the static mount; log a warning and keep the API running so a built UI is optional, not a startup dependency.
- **Bundle size from highlighter + markdown + motion** → Code-split heavy views (documents/telemetry), lazy-load the syntax highlighter, and prefer per-language highlighter registration.
- **Optimistic UI drift vs. server truth** → Reconcile via TanStack Query invalidation on settled mutations; roll back optimistic entries on error with a toast.
- **Trade-off: WS-primary streaming** adds a second socket lifecycle to manage, accepted for richer `usage`/cancel semantics; SSE fallback limits the blast radius if WS is unavailable.

## Testing & Verification

The goal is fast, deterministic frontend tests that run in CI **without a backend**: HTTP is mocked with **msw** (Mock Service Worker) and streaming/metrics sockets with a small **mock WebSocket** helper. An optional Playwright smoke runs only against a real backend (not in the default CI gate).

### Tooling
- **Vitest** + **React Testing Library** (`@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`) in jsdom — component/unit tests.
- **msw** — intercepts `/api/*` and `/v1/*` HTTP (including SSE bodies) at the network layer; a shared `handlers.ts` defines default success responses plus per-test overrides for error/empty payloads. Runs in CI, no backend.
- **Mock WebSocket helper** (`test/mockWebSocket.ts`) — a fake `WebSocket` installed on `globalThis` that lets tests drive `start`/`token`/`done`/`error` events for `/ws/chat` and push metrics samples for `/ws/metrics`, plus simulate `close`/disconnect to exercise reconnect and polling fallback. No backend.
- **@axe-core/react** (or `vitest-axe`) — automated accessibility assertions on rendered views.
- **Playwright** (optional) — end-to-end smoke for the core chat flow against a running `vite dev` + FastAPI backend; tagged `@e2e` and excluded from the default CI test run.

### Component / unit tests (mocked network — CI-safe)
- **Chat input**: empty/whitespace submit is prevented (send disabled); Enter sends, Shift+Enter newlines; cancel control appears during an active stream and re-enables input on cancel.
- **Message rendering**: streamed tokens append in order; markdown + GFM render; fenced code block highlights and exposes a working copy button; embedded HTML is sanitized; autoscroll follows the bottom and pauses when scrolled up.
- **Streaming via mock WS**: `start`→`token*`→`done` renders the response and records `usage`; an `error` event shows an inline error + retry; mid-stream `close` keeps partial text and surfaces reconnect/error; switching conversation mid-stream detaches the stream.
- **SSE fallback (msw)**: when the mock WS fails to open, the SSE `POST /v1/chat/completions` path streams tokens.
- **Conversation sidebar**: create/select/rename/delete call the right endpoints and update optimistically.
- **Model panel**: lists models with status + active marker; select calls `POST /api/models/select` (optimistic, reconcile); 409 keeps prior active with a warning; rapid switching settles on the last; download shows pending then resolves; offline 409 download warns.
- **Telemetry dashboard**: mock WS metrics samples extend the trend charts; on WS `close`, polling `GET /api/system/metrics` (msw) takes over and reconnect is attempted; per-response `usage` renders tokens/tokens-per-sec/latency.
- **Upload zone**: accepts pdf/docx/pptx/md; rejects unsupported types and oversized files with inline validation; multipart `POST /api/documents` shows progress and polls processing status to ready.
- **Documents / RAG / search**: list/delete; RAG toggle sets `use_rag`/`document_ids`; citations render when present and are omitted when empty; search renders results and surfaces offline web warnings.
- **App shell / settings / theme**: nav switches views; theme toggle persists and respects system preference; connectivity toggle persists via `PUT /api/settings` and disables online-only controls offline; settings save/load failures surface non-blocking errors.

### Loading / error / empty-state tests
For each data view (conversations, models, documents, search, settings, metrics): assert the **skeleton/loading** state (msw delayed response), the **error** state with a retry affordance (msw error response or unreachable), and the **empty** state (msw empty payload) — verifying no view renders blank on failure.

### Offline-mode test
With connectivity set to "offline", assert online-only controls (web search source, MCP actions, model download) are disabled/hidden with an explanatory message, and that attempting them surfaces a non-blocking warning.

### Accessibility checks
Run axe on the shell and each primary view (no serious/critical violations); assert keyboard operation of send/cancel/new-chat, visible focus rings, labeled controls, and live-region announcements for stream start/done and toasts.

### Optional end-to-end smoke (Playwright, needs backend)
Against a live `vite dev` + FastAPI: open the app, send a message, observe streamed tokens to completion, verify the metrics dashboard updates and the active model is shown. Tagged `@e2e`; **not** part of the default CI gate.

### Manual verification
1. Start the FastAPI backend (`127.0.0.1:8000`) and `vite dev` in `ui/`.
2. Chat: send a message, watch tokens stream, cancel mid-stream, switch conversations mid-stream, create/rename/delete a conversation.
3. Models: list, switch active, trigger a download (online), confirm offline 409 warning.
4. Telemetry: confirm the dashboard updates live, then kill the metrics socket and confirm polling fallback.
5. Documents: drag-drop a PDF, reject an unsupported/oversized file, delete a document, toggle RAG, confirm citations.
6. Search: document search results; web search warning while offline.
7. Settings: change connectivity mode + temperature, reload, confirm persistence; simulate a save failure.
8. Cross-cutting: toggle light/dark, exercise a small/mobile viewport (sidebar/inspector drawers), tab through controls with the keyboard.
