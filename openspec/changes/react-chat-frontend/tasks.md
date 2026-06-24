## 1. Scaffold and tooling

- [x] 1.1 Create the Vite + React + TypeScript app in `ui/` with strict TS config
- [x] 1.2 Install and configure Tailwind CSS (config, base styles, content paths)
- [x] 1.3 Initialize shadcn/ui and add base primitives (button, dialog, sheet, tabs, slider, dropdown, tooltip, toast/sonner, skeleton)
- [x] 1.4 Add dependencies: TanStack Query, Zustand, framer-motion, react-markdown, remark-gfm, rehype-sanitize, syntax highlighter, theme provider
- [x] 1.5 Configure `vite.config.ts` dev proxy for `/api`, `/v1`, `/ws*` (ws:true) to `http://127.0.0.1:8000`
- [x] 1.6 Set up project structure: `components/ui`, `components`, `features/*`, `lib`, `store`, `hooks`, `types`

## 2. Cross-change types and client layer

- [x] 2.1 Add `types/` mirroring shared-brief shapes (models, conversations, messages, documents, search, settings, metrics, usage)
- [x] 2.2 Build typed `lib/api` HTTP client and TanStack Query keys/hooks for `/api/*` and `/v1/*`
- [x] 2.3 Build `lib/ws` WebSocket clients for `/ws/chat` (start/token/done/error) and `/ws/metrics` with reconnect/backoff
- [x] 2.4 Add graceful-degradation handling for missing endpoints (404) and warning payloads

## 3. App shell, theming, settings (capability: app-shell)

- [x] 3.1 Build the three-zone layout (sidebar nav + history, main, right inspector) with router and responsive drawers
- [x] 3.2 Implement dark/light theme provider with persistence and system-preference default
- [x] 3.3 Implement global online/offline connectivity-mode toggle persisted via `/api/settings`, gating online-only actions
- [x] 3.4 Build the settings panel (connectivity mode, search provider/keys, MCP servers, default temperature) over `GET/PUT /api/settings`

## 4. Chat experience (capability: chat-ui)

- [x] 4.1 Build conversation sidebar with create/select/rename/delete over `/api/conversations*`
- [x] 4.2 Build the message list with optimistic user + pending assistant rendering and skeletons
- [x] 4.3 Implement streaming over `WS /ws/chat` with token append, done/usage capture, and error handling
- [x] 4.4 Add SSE fallback via `POST /v1/chat/completions` (stream:true) when WS is unavailable
- [x] 4.5 Add cancel-in-progress control that preserves partial output
- [x] 4.6 Render sanitized markdown + GFM with syntax-highlighted code blocks and copy-to-clipboard
- [x] 4.7 Add temperature control bounded by backend limits, defaulting to `default_temperature`

## 5. Models and telemetry (capability: model-dashboard)

- [x] 5.1 Build the model list view (status, params, quant, size, active marker) from `/v1/models` / `/api/models`
- [x] 5.2 Implement select/switch active model via `POST /api/models/select` with optimistic update and 409 handling
- [x] 5.3 Implement trigger download via `POST /api/models/{id}/download` with pending state and offline warning
- [x] 5.4 Build the live device-usage dashboard from `WS /ws/metrics` with polling fallback to `GET /api/system/metrics`
- [x] 5.5 Render CPU/RAM/GPU trend charts (ring buffer) and per-response token/tokens-per-sec/latency from `usage`

## 6. Documents, RAG, and search (capability: document-ui)

- [x] 6.1 Build drag-and-drop upload zone with type validation and multipart `POST /api/documents` + progress
- [x] 6.2 Build document list with metadata/status, delete via `DELETE /api/documents/{id}`, and processing-status polling
- [x] 6.3 Add RAG toggle and optional document scoping that sets `use_rag`/`document_ids` on chat requests
- [x] 6.4 Render `citations` alongside assistant messages, linked to source documents
- [x] 6.5 Build search interface over `POST /api/search` (documents/web) with results display and warning surfacing

## 7. Polish, accessibility, and production serving

- [x] 7.1 Add framer-motion transitions/micro-interactions gated on `prefers-reduced-motion`
- [x] 7.2 Audit accessibility: keyboard operation/shortcuts, focus rings, ARIA labels, live-region announcements, AA contrast
- [x] 7.3 Code-split heavy views and lazy-load the syntax highlighter
- [x] 7.4 Wire `vite build` and update `app/main.py`/`app/controllers.py` to serve `ui/dist` (SPA fallback) replacing placeholder HTML, guarding missing build
- [x] 7.5 Verify end-to-end against a running backend (chat, models, metrics, documents, search, settings)

## 8. Testing & Verification

- [x] 8.1 Set up Vitest + React Testing Library (jsdom, jest-dom, user-event) and a test script that runs in CI
- [x] 8.2 Set up msw with a shared `handlers.ts` (default success responses for `/api/*` and `/v1/*`, including SSE) and per-test error/empty overrides
- [x] 8.3 Add a mock WebSocket helper that drives `/ws/chat` (start/token/done/error, mid-stream close) and `/ws/metrics` (samples, disconnect) without a backend
- [x] 8.4 Chat panel tests: streaming append + usage capture, error+retry, cancel preserves partial, mid-stream disconnect, switch-conversation-mid-stream, SSE fallback, empty-submit prevented
- [x] 8.5 Model panel tests: list + active marker, optimistic select + reconcile, 409 keeps prior active, rapid switching settles last, download pending/resolve, offline-download warning
- [x] 8.6 Telemetry tests: mock-WS samples extend charts, WS-drop polling fallback + reconnect, metrics-unavailable placeholder, per-response usage display
- [x] 8.7 Upload zone tests: accepted types upload with progress + processing poll; unsupported type and oversized file inline-rejected; upload failure handled
- [x] 8.8 Documents/RAG/search + app-shell/settings/theme tests: list/delete, RAG flags, citations present/absent, search results + offline web warning, theme persist, connectivity toggle, settings save/load failures
- [x] 8.9 Loading/error/empty-state tests across all data views (skeleton, retry affordance, friendly empty) — no view renders blank on failure
- [x] 8.10 Offline-mode test: web-search/MCP/download controls disabled or hidden with explanation
- [x] 8.11 Accessibility checks: axe on shell + each primary view (no serious/critical), keyboard send/cancel/new-chat, focus rings, labels, live-region announcements
- [x] 8.12 Optional Playwright `@e2e` chat-flow smoke against a running backend (excluded from default CI gate)
- [x] 8.13 Document a manual verification checklist (each panel + responsive/mobile drawers + light/dark + keyboard) and confirm which tests mock the network so CI needs no backend
