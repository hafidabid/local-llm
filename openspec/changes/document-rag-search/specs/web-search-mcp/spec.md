## ADDED Requirements

### Requirement: Connectivity mode and probing
The system SHALL own a persisted `connectivity_mode` setting with values
`auto | online | offline`. In `offline` mode all network features are disabled; in
`online` mode they are enabled; in `auto` mode the system SHALL probe connectivity
(short-timeout, cached with TTL, off the request path) and treat unreachable as
offline for that window. Probing SHALL never raise out of startup or a request.

#### Scenario: Auto mode degrades to offline when unreachable
- **WHEN** `connectivity_mode` is `auto` and the connectivity probe fails
- **THEN** network features are treated as unavailable and requests degrade to
  local-only behavior with a warning, without error

#### Scenario: Explicit offline disables network features
- **WHEN** `connectivity_mode` is `offline`
- **THEN** web search and MCP are disabled and no network calls are attempted

#### Scenario: Explicit online enables network features
- **WHEN** `connectivity_mode` is `online`
- **THEN** web search and MCP are enabled without probing and network-dependent
  requests are attempted

#### Scenario: Auto mode probing flips between online and offline
- **WHEN** `connectivity_mode` is `auto` and connectivity transitions (probe
  succeeds in one TTL window and fails in the next)
- **THEN** the effective mode flips accordingly between online and offline across
  windows, enabling network features when reachable and degrading with a warning
  when not, using the cached probe result within each TTL window

### Requirement: Pluggable web search (online only)
The system SHALL support pluggable web search providers selected via the
`search_provider` setting, defaulting to DuckDuckGo (no API key) with optional
Tavily and Brave providers keyed via `search_api_keys`. Web search SHALL run only
when effective connectivity is online and `"web"` is in the request `sources`, and
SHALL set `used_web` accordingly.

#### Scenario: Default DuckDuckGo web search online
- **WHEN** the app is online and a client `POST`s `/api/search` with `sources:
  ["documents", "web"]` and no provider configured
- **THEN** the system queries DuckDuckGo, merges web results with document results,
  and returns the response with `used_web: true`

#### Scenario: Configured keyed provider
- **WHEN** `search_provider` is `tavily` (or `brave`) with a valid key in
  `search_api_keys` and the app is online
- **THEN** the system uses that provider for the `"web"` source

#### Scenario: Web search requested while offline
- **WHEN** a client requests `sources: ["web"]` but the app is offline or
  unreachable
- **THEN** the system returns document/local results only with `used_web: false`
  and a `warnings` entry explaining web search was unavailable, without crashing

#### Scenario: Keyed provider missing its API key
- **WHEN** a keyed provider is selected but no valid key is present in
  `search_api_keys`
- **THEN** web search degrades with a warning and `used_web: false` rather than
  failing the request

#### Scenario: Web search provider unreachable or times out
- **WHEN** the app is online but the selected web-search provider is unreachable,
  errors, or times out
- **THEN** the system returns document/local results only with `used_web: false`
  and a `warnings` entry describing the failure, without crashing the request

### Requirement: MCP client tool exposure (online only)
The system SHALL act as an MCP client, connecting to servers configured in the
`mcp_servers` settings array (online only), listing their tools, and surfacing
those tools to the model so it can invoke them during chat, feeding results back
into the conversation.

#### Scenario: Configured MCP server tools are surfaced
- **WHEN** the app is online and `mcp_servers` lists a reachable server
- **THEN** the system connects, lists the server's tools, and makes them available
  to the model during chat

#### Scenario: Unreachable or misconfigured MCP server
- **WHEN** a configured MCP server is absent, misconfigured, or unreachable
- **THEN** the system skips that server with a warning and continues, never
  blocking startup or a chat request

#### Scenario: MCP disabled offline
- **WHEN** the app is offline
- **THEN** MCP connections are not attempted and MCP tools are not surfaced

#### Scenario: MCP client library missing
- **WHEN** the app is online and `mcp_servers` is configured but the MCP client
  library is not installed
- **THEN** the system records a warning that MCP is unavailable, surfaces no MCP
  tools, and continues serving chat without crashing

### Requirement: Graceful degradation and warnings
All web-search and MCP operations SHALL degrade gracefully: any missing library,
unreachable provider/server, missing key, or offline condition SHALL surface a
warning in the response `warnings` channel and be logged, and SHALL NOT crash
startup or a request.

#### Scenario: Remote failure surfaces a warning, not a crash
- **WHEN** a web-search provider or MCP server raises or times out during a request
- **THEN** the system catches the failure, returns available local results plus a
  descriptive `warnings` entry, and logs the failure
