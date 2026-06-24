## ADDED Requirements

### Requirement: Frontend scaffold in ui/
The system SHALL provide a React + Vite + TypeScript application located in `ui/`, styled with Tailwind CSS and shadcn/ui, that builds to static assets via `vite build`.

#### Scenario: Developer starts the dev server
- **WHEN** a developer runs the Vite dev server in `ui/`
- **THEN** the application compiles with TypeScript and renders the app shell in the browser with hot module replacement enabled

#### Scenario: Production build emits static assets
- **WHEN** a developer runs `vite build` in `ui/`
- **THEN** the system produces a `ui/dist` directory containing `index.html` and hashed JS/CSS assets ready to be served statically

### Requirement: Application layout with sidebar, main, and inspector
The system SHALL present a three-zone layout: a left sidebar with primary navigation (Chat, Models, Documents, Settings) and conversation history, a center main area showing the active view, and a right inspector panel showing context-sensitive content.

#### Scenario: User navigates between sections
- **WHEN** a user selects a primary navigation item in the sidebar
- **THEN** the center main area shows the corresponding view and the selected item is visually indicated as active

#### Scenario: Layout adapts to narrow viewports
- **WHEN** a user views the app on a narrow viewport
- **THEN** the sidebar and inspector collapse into toggleable drawers so the main content remains usable

### Requirement: Dark and light theming
The system SHALL support dark and light themes, persist the user's choice, and honor the operating system color-scheme preference on first load.

#### Scenario: User toggles theme
- **WHEN** a user toggles the theme control
- **THEN** the interface switches between dark and light without a full page reload and the choice persists across reloads

#### Scenario: First load respects system preference
- **WHEN** a user opens the app for the first time with no saved theme
- **THEN** the interface uses the operating system's preferred color scheme

### Requirement: Online/offline connectivity mode toggle
The system SHALL provide a global control to set connectivity mode to "auto", "online", or "offline", persisted via `PUT /api/settings` under `connectivity_mode`, and SHALL visibly indicate the current effective mode.

#### Scenario: User switches to offline mode
- **WHEN** a user sets connectivity mode to "offline"
- **THEN** the system persists `connectivity_mode` via the settings endpoint and disables or hides online-only actions (web search, MCP, model download)

#### Scenario: Online-only feature unavailable while offline
- **WHEN** a user attempts an online-only action while in offline mode
- **THEN** the system prevents the action and surfaces a non-blocking warning explaining online mode is required

### Requirement: Settings panel
The system SHALL provide a settings panel to view and edit connectivity mode, search provider and API keys, MCP servers, and default temperature, reading from `GET /api/settings` and saving via `PUT /api/settings`.

#### Scenario: User saves settings
- **WHEN** a user edits a setting and confirms
- **THEN** the system persists the changed key(s) via `PUT /api/settings` and reflects the saved values on reload

#### Scenario: Settings load on open
- **WHEN** a user opens the settings panel
- **THEN** the system loads current values from `GET /api/settings` and populates the form, showing a skeleton state while loading

#### Scenario: Settings save failure is handled
- **WHEN** a user confirms a settings change and `PUT /api/settings` fails or the backend is unreachable
- **THEN** the system surfaces a non-blocking error, keeps the user's edits in the form for retry, and does not falsely indicate the values were saved

#### Scenario: Settings load failure is handled
- **WHEN** `GET /api/settings` fails or the backend is unreachable
- **THEN** the system surfaces a non-blocking error with a retry affordance rather than rendering a blank or broken settings form

### Requirement: Development proxy to FastAPI backend
The system SHALL configure the Vite dev server to proxy `/api`, `/v1`, and `/ws*` requests (including WebSocket upgrades) to the FastAPI backend at `http://127.0.0.1:8000`.

#### Scenario: API request during development
- **WHEN** the frontend issues a request to `/api/...` or `/v1/...` from the dev server
- **THEN** the request is proxied to `127.0.0.1:8000` and the response is returned without cross-origin errors

#### Scenario: WebSocket connection during development
- **WHEN** the frontend opens a WebSocket to `/ws/chat` or `/ws/metrics` from the dev server
- **THEN** the connection is proxied to the backend and streams messages successfully

### Requirement: Production static serving by FastAPI
The system SHALL serve the built `ui/dist` assets from FastAPI, replacing the placeholder HTML route at `GET /`, and SHALL not crash startup when the build output is absent.

#### Scenario: Built app served at root
- **WHEN** a user requests `GET /` in production with `ui/dist` present
- **THEN** FastAPI returns the built single-page application instead of the placeholder HTML

#### Scenario: SPA deep-link fallback
- **WHEN** a user requests a non-API client route that has no static file
- **THEN** FastAPI returns `index.html` so client-side routing can resolve the route

#### Scenario: Missing build output does not crash startup
- **WHEN** the backend starts without a `ui/dist` directory
- **THEN** the API continues to run and the static mount logs a warning rather than failing startup
