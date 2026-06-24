## Context

The existing backend (FastAPI + MLX) chats with a single local model and has no
retrieval layer. The companion changes add a model registry with an embedding
model (`multi-model-backend`), an SQLite layer with `documents`,
`document_chunks`, and `settings` tables plus an `app/db.py` accessor
(`sqlite-persistence`), and device/token telemetry (`device-token-telemetry`).

This change layers document RAG and an online tool/search surface on top. It must
work fully offline (local parsing, local embeddings or keyword search) and add
network-dependent features (web search, MCP) only when connectivity is available.
Nothing here may crash startup or a request; remote failures degrade with a
warning surfaced to the client.

### Cross-change contracts

The shared brief (`scratchpad/shared-brief.md`) is the single source of truth.
This change **owns** the connectivity-mode concept and the documents/search/RAG/
MCP API shapes; it **consumes** contracts it does not redefine:

- `multi-model-backend` owns the model registry; this change reads the active
  **embedding** model (`role: "embedding"`, e.g. `mlx-community/bge-small-en-v1.5`)
  via `embedding_model_id`. Do not redefine the registry.
- `sqlite-persistence` owns `data/app.db`, the `documents` / `document_chunks` /
  `settings` tables, and `app/db.py`. This change adds the **sqlite-vec virtual
  table** alongside `document_chunks` and an FTS5 table; both are created with
  `CREATE ... IF NOT EXISTS` and are optional.
- `device-token-telemetry` is an optional dependency (embedding latency may be
  reported through it; not required).

**Dependency ordering:** implement after `multi-model-backend` and
`sqlite-persistence`; `device-token-telemetry` optional; consumed by
`react-chat-frontend`.

## Goals / Non-Goals

**Goals:**
- Ingest pdf/docx/pptx/md/plain reliably, with per-format extraction and graceful
  degradation when an optional parser library is missing.
- Token-based chunking with overlap for good retrieval granularity.
- Local semantic search via the registry embedding model + `sqlite-vec`, with a
  zero-dependency FTS5 keyword fallback so search always works offline.
- RAG chat: retrieve, inject context, return structured citations.
- Online-only pluggable web search (default DuckDuckGo) and an MCP client that
  surfaces configured-server tools to the model.
- A single connectivity-mode model (`auto|online|offline`) with probing, and a
  consistent `warnings: []` degradation channel.

**Non-Goals:**
- OCR of scanned/image PDFs (text-layer extraction only; warn when empty).
- Cross-document reranking models, query rewriting, or agentic multi-hop RAG.
- Hosting/registering MCP servers (we are only a client) or building web crawlers.
- Migrations framework, external vector DB, or non-Apple-Silicon runtimes.
- Streaming partial ingestion progress (status is coarse-grained per document).

## Decisions

### 1. Parsing libraries per format + missing-lib degradation
- PDF: `pypdf` (text-layer extraction). DOCX: `python-docx`. PPTX: `python-pptx`
  (concatenate slide text/notes). Markdown/plain/`.txt`/`.text`: read as UTF-8;
  optionally strip Markdown via `markdown` + a tag stripper, else store raw text.
- Each parser is imported **lazily inside the parse function** (matching app/*
  conventions). If the optional library is missing or raises, ingestion marks the
  document `status="failed"` (or `"partial"` if some text extracted), records a
  warning, and **never** raises out of the request.
- MIME/extension drives parser selection; unknown types are rejected with a 415
  and a clear message rather than a crash.
- *Alternative considered:* a single universal extractor (`unstructured`,
  `textract`). Rejected: heavy, many transitive deps, harder to keep offline.

### 2. Chunking strategy
- Token-based chunks of ~512 tokens with ~64-token overlap (configurable
  constants). Token counting uses the embedding model's tokenizer when available,
  else `tiktoken`, else a whitespace/char heuristic (~4 chars/token).
- Chunks preserve `ordinal` and source offsets so citations can point back to a
  document + chunk. Empty/whitespace chunks are dropped.
- *Alternative:* fixed character windows. Rejected: token budgets matter for both
  embedding context and prompt injection.

### 3. Embeddings via the registry embedding model
- Use the registry model with `role: "embedding"` (resolved from
  `embedding_model_id`, default e.g. `mlx-community/bge-small-en-v1.5`).
- Backend abstraction `embed_texts(texts) -> list[vector]`: try MLX embedding path
  first, then `sentence-transformers` if installed, else signal "embeddings
  unavailable" (no exception). Imports are lazy.
- Vectors are L2-normalized; cosine similarity == dot product for ranking.
- *Alternative:* call an external embedding API. Rejected: must stay offline.

### 4. sqlite-vec availability detection + FTS5 fallback
- On startup, attempt to load the `sqlite-vec` extension into the connection. If
  it loads AND embeddings are available, create a `vec_chunks` virtual table and
  index chunk vectors there (`USING vec0(embedding float[N])`).
- Detection is wrapped in try/except; failure logs a WARNING and sets a capability
  flag `vector_search_enabled=False`.
- **Fallback:** always maintain an FTS5 table (`chunks_fts USING fts5(text,...)`)
  built from chunk text. When vector search is unavailable (no sqlite-vec, no
  embeddings, or empty index), `POST /api/search` and RAG retrieval transparently
  use FTS5 BM25 keyword ranking and add a `warnings` entry noting the fallback.
- If FTS5 itself is unavailable (rare), fall back to a SQL `LIKE` scan with a
  warning. Search therefore never errors due to missing extensions.
- *Alternative:* require sqlite-vec. Rejected: breaks the offline/no-extension
  guarantee.

### 5. Retrieval + prompt injection + citation format
- Retrieval: embed the query (or tokenize for FTS5), fetch `top_k` chunks
  (default 5), optionally filtered by `document_ids`.
- Injection: prepend a system/context block listing numbered sources, e.g.
  `[1] <filename> (chunk <ordinal>): <chunk text>` and instruct the model to cite
  `[n]`. Context is truncated to a token budget to protect the model window.
- Response `citations`: array of
  `{ index, document_id, filename, chunk_ordinal, snippet, score }`.
  `POST /api/search` results use `{ source, title, snippet, score, citation }`
  where `citation` is a human-readable reference string.
- *Alternative:* opaque "chunks" without numbering. Rejected: citations are a
  first-class requirement.

### 6. Connectivity-mode probing (owned here)
- Setting `connectivity_mode` ∈ `auto|online|offline` (persisted via settings).
  `offline` disables all network features; `online` enables them; `auto` probes.
- Probe = a short-timeout HEAD/GET to a small set of reliable endpoints (and/or the
  configured search provider) with a cached result and a TTL, run off the request
  path. Probe failures mean "treat as offline" for that window, never an error.
- Network-dependent handlers check effective mode first; when offline they return
  the local result plus a `warnings` entry instead of failing.

### 7. Web search provider abstraction
- A `WebSearchProvider` interface (`search(query, top_k) -> results`). Default
  implementation: **DuckDuckGo** (`duckduckgo-search` / DDG HTML, no API key).
  Optional `tavily` and `brave` providers selected via `search_provider` and keyed
  via `search_api_keys`. Provider chosen from settings at call time.
- Web search only runs when effective mode is online and `"web"` ∈ `sources`.
  Missing key for a keyed provider, an unreachable provider, or offline mode all
  degrade: return local-only results + a warning, `used_web=false`.
- *Alternative:* hardcode one provider. Rejected: brief requires pluggability.

### 8. MCP client integration
- Use the official Python **MCP client** library (`mcp` /
  `modelcontextprotocol`), lazily imported. Configured servers come from the
  `mcp_servers` settings array (each: name, transport, command/url, args/env).
- On entering online mode, connect to configured servers, list their tools, and
  expose them to the model as callable tools during chat; tool-call results are
  fed back into the conversation. Connections are pooled/lazy and time-bounded.
- Any server absent, misconfigured, or unreachable is **skipped** with a warning;
  it never blocks startup or a chat request. Offline mode disables MCP entirely.
- *Alternative:* reimplement the MCP protocol. Rejected: use the standard lib.

### 9. Graceful-degradation / warning model
- A uniform `warnings: []` channel (list of `{ code, message }` or strings) is
  attached to search responses, ingestion results, and RAG/chat responses whenever
  a feature degrades (missing lib, no extension, offline, unreachable provider).
- All failure-prone operations are wrapped; the contract is **warn, don't crash**.
  Warnings are also logged via `app.helpers.logger`.

## Risks / Trade-offs

- **Optional-dependency sprawl:** many parsers/extensions are optional. Mitigation:
  lazy imports + capability flags + warnings; core search always works via FTS5.
- **Embedding/sqlite-vec drift:** changing the embedding model changes vector
  dimensionality. Mitigation: store the embedding model id/dim with the vec table;
  on mismatch, rebuild or fall back to FTS5 with a warning.
- **Memory pressure:** embedding large corpora on-device competes with the chat
  model for unified memory. Mitigation: batch embedding, configurable batch size,
  and surface telemetry; ingestion runs off the request thread.
- **PDF extraction quality:** scanned PDFs yield no text (no OCR in scope).
  Mitigation: mark `partial`/`failed` with a warning so the user understands.
- **MCP/web latency & trust:** remote tools/searches add latency and untrusted
  content. Mitigation: timeouts, online-only gating, and clear citation/provenance
  so injected content is attributable.
- **Connectivity probe flakiness:** false negatives could disable online features.
  Mitigation: cached probe with TTL, explicit `online` override available.

## Testing & Verification

All tests run **offline in CI**: every network-dependent test (web search, MCP,
connectivity probe) MUST mock HTTP / transport so the suite never touches the
network. Optional-library paths are exercised by simulating `ImportError`.

### Parser unit tests
- Tiny committed sample fixtures, one per format: `sample.pdf` (with a real text
  layer), `sample.docx`, `sample.pptx`, `sample.md`, `sample.txt`. Each parser
  test asserts expected text is extracted.
- Image-only / no-text-layer PDF fixture → asserts empty extraction → `partial`/
  `failed` status + warning, no raise.
- Corrupt/truncated file and (if feasible) password-protected PDF → `failed` +
  warning, no raise.
- Unicode/multilingual fixture → asserts non-ASCII characters round-trip intact.
- **Missing-lib degradation:** monkeypatch the import (or `sys.modules` entry) to
  raise `ImportError` for `pypdf` / `python-docx` / `python-pptx`; assert the
  document is marked `failed`/`partial` with a warning and no exception escapes.

### Chunker tests
- Stub the token counter to a deterministic function; assert chunk count, that each
  chunk respects the size limit, and that consecutive chunks overlap by the
  configured amount.
- Boundary cases: text shorter than one chunk (single chunk), text exactly at a
  boundary, very large input (many chunks, contiguous `ordinal`), and
  empty/whitespace-only regions dropped.

### Embedding + retrieval tests (stubbed)
- Inject a **stub `embed_texts`** returning fixed deterministic vectors (no model
  download) so retrieval ordering is asserted deterministically.
- Assert vectors are L2-normalized and that cosine/dot ranking returns the expected
  top_k order.
- Embedding-unavailable path: stub `embed_texts` to signal unavailable → assert
  keyword fallback is taken with a warning.
- Dimensionality-mismatch path: store vectors of one dim, switch stub to another →
  assert rebuild-or-fallback with warning.

### sqlite-vec-present vs FTS5-fallback tests
- With sqlite-vec loadable: assert `vec_chunks` is created and vector search runs.
- With sqlite-vec load forced to fail (monkeypatch the load to raise): assert
  startup does not crash, capability flag is `False`, and search uses FTS5 BM25 with
  a fallback warning.
- With FTS5 also unavailable: assert `LIKE` last-resort scan returns results + a
  warning.

### Search endpoint tests
- `POST /api/search` over an in-memory/temp DB: documents-only offline →
  `used_web: false`, ranked results.
- Empty corpus → empty `results`, no error. Empty/whitespace query → 422 or empty
  results. `top_k` larger than indexed chunks → returns all available.

### Document endpoint tests
- `POST /api/documents` multipart for each supported format → record + status.
- Unsupported type → 415; oversized → 413; empty file → `failed`/`partial` warning.
- `GET /api/documents`, `GET /api/documents/{id}` (status + chunk count),
  `DELETE /api/documents/{id}` (cascade chunks + index). Nonexistent `GET`/`DELETE`
  → 404. Duplicate upload → two distinct records.

### RAG context-injection + citation tests
- With a stubbed embedder and a stubbed model-generate function, assert the injected
  prompt contains a numbered context block (`[n] filename (chunk ordinal): text`).
- Assert the response `citations` array has one attributed entry per source chunk
  (`index, document_id, filename, chunk_ordinal, snippet, score`).
- Token-budget test: many chunks → assert lowest-ranked chunks dropped to fit
  budget. No-match / empty-corpus → answers alone, empty `citations`, warning.
- `document_ids` scoping (existing and nonexistent) honored.

### Web-search provider tests (network mocked)
- Mock the HTTP client / `duckduckgo-search`; assert DuckDuckGo default parses and
  returns merged results with `used_web: true` when online.
- Keyed provider (Tavily/Brave) selected with a stub key → provider invoked.
- **Offline / degradation paths (no network):** offline mode → local-only,
  `used_web: false` + warning; missing API key → warning, `used_web: false`;
  provider raises/times out (mocked) → local-only + warning, no crash.

### MCP client tests (stub/mock server)
- Mock the MCP client transport / use an in-process stub server: assert tool listing
  surfaces tools to the model and that tool-call results feed back.
- Unreachable/misconfigured server (mock raises) → skipped with warning, chat
  continues. Missing MCP library (simulated `ImportError`) → warning, no tools, no
  crash. Offline → no connection attempted.

### Connectivity-probe tests (network mocked)
- Mock the probe transport: success → effective online; failure → effective offline
  + warning, never raises. TTL caching asserted (probe not re-run within TTL).
  Auto-mode flip across two windows (success then failure) asserted.

### Manual verification steps
1. Start the backend; upload one file of each format via `POST /api/documents`;
   confirm each reaches `ready` and `GET /api/documents/{id}` shows a chunk count.
2. `POST /api/search {sources:["documents"]}` returns ranked results offline.
3. Chat with `use_rag: true`; confirm the answer cites `[n]` and `citations` is
   populated; repeat with no matching docs → empty citations + warning.
4. Toggle `connectivity_mode` offline; confirm `sources:["web"]` returns
   `used_web:false` + warning; toggle online and confirm web results appear.
5. With no sqlite-vec installed, confirm startup logs the FTS5-fallback warning and
   search still returns results.
