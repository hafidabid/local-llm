## 1. Dependencies and capability detection

- [x] 1.1 Add optional deps to project requirements: `pypdf`, `python-docx`,
  `python-pptx`, `markdown`, `sqlite-vec`, `tiktoken`, `duckduckgo-search`/`httpx`,
  MCP client lib (`mcp`), guarding each with lazy imports.
- [x] 1.2 Add a capability-detection module: detect sqlite-vec load, FTS5
  availability, embedding model availability, and parser-library presence; expose
  capability flags + a warnings list.
- [x] 1.3 Add config constants: chunk size/overlap, default top_k, context token
  budget, embedding batch size, probe TTL/timeout.

## 2. Connectivity mode (owned contract)

- [x] 2.1 Read/write `connectivity_mode` (`auto|online|offline`) via the settings
  store.
- [x] 2.2 Implement a cached, short-timeout connectivity probe (off the request
  path) with TTL; resolve an effective-online helper used by network features.
- [x] 2.3 Ensure probe failures never raise out of startup or requests.

## 3. Document ingestion

- [x] 3.1 Implement per-format extractors (pdf/docx/pptx/md/plain) with lazy
  imports and per-format failure handling (warn, mark `partial`/`failed`).
- [x] 3.2 Implement token-based chunker (size + overlap) using the embedding
  tokenizer / tiktoken / heuristic fallback; drop empty chunks.
- [x] 3.3 Persist `documents` and `document_chunks` via `app/db.py`; implement the
  status lifecycle (`processing` → `ready` / `partial` / `failed`).
- [x] 3.4 Add `POST /api/documents` (multipart upload + 415 on unsupported type),
  running extraction/chunking/indexing off the request thread.
- [x] 3.5 Add `GET /api/documents`, `GET /api/documents/{id}` (status + chunk
  count), `DELETE /api/documents/{id}` (cascade chunks + index entries).

## 4. Embeddings and indexing

- [x] 4.1 Implement `embed_texts` abstraction (MLX then sentence-transformers),
  L2-normalize, lazy imports, batch processing.
- [x] 4.2 Create the `sqlite-vec` virtual table when available; store chunk vectors
  with embedding model id/dim; handle dimensionality mismatch (rebuild or warn).
- [x] 4.3 Create and maintain the FTS5 `chunks_fts` table from chunk text.

## 5. Search

- [x] 5.1 Implement vector retrieval (cosine/dot) over the vec table for top_k,
  with optional `document_ids` filter.
- [x] 5.2 Implement FTS5 (BM25) retrieval as fallback, plus a `LIKE` last-resort
  fallback; add warnings when degraded.
- [x] 5.3 Add `POST /api/search` `{ query, sources, top_k }` returning
  `{ results, used_web, warnings }`; documents source works fully offline.

## 6. RAG chat

- [x] 6.1 Extend chat request models with `use_rag` and `document_ids?`; response
  with `citations: []`.
- [x] 6.2 Implement retrieval + numbered/attributed context injection within the
  token budget.
- [x] 6.3 Build the `citations` array; handle empty-corpus/no-match (answer alone +
  warning + empty citations).

## 7. Web search (online only)

- [x] 7.1 Define `WebSearchProvider` interface; implement DuckDuckGo default
  (no key).
- [x] 7.2 Implement Tavily and Brave providers selected via `search_provider` /
  keyed via `search_api_keys`.
- [x] 7.3 Gate web source on effective-online + `"web"` in sources; merge with
  document results; set `used_web`; degrade with warnings (offline, missing key,
  unreachable).

## 8. MCP client (online only)

- [x] 8.1 Implement MCP client connecting to `mcp_servers` settings entries (lazy,
  time-bounded, pooled), online only.
- [x] 8.2 List server tools and surface them to the model during chat; feed tool
  results back into the conversation.
- [x] 8.3 Skip absent/misconfigured/unreachable servers with warnings; disable MCP
  entirely when offline.

## 9. Warnings, validation, and wiring

- [x] 9.1 Implement the uniform `warnings: []` channel across ingestion, search,
  and RAG/chat responses; log via `app.helpers.logger`.
- [x] 9.2 Wire new routes into the API router and register startup index/extension
  bootstrap (`CREATE ... IF NOT EXISTS`, never fail startup).
- [x] 9.3 Validate the change: `openspec validate document-rag-search --strict`.

## 10. Testing & Verification

- [x] 10.1 Add tiny sample fixture files, one per format (`sample.pdf` with a text
  layer, `sample.docx`, `sample.pptx`, `sample.md`, `sample.txt`), plus an
  image-only/no-text-layer PDF and a corrupt-file fixture.
- [x] 10.2 Parser unit tests per format (assert extracted text), plus empty,
  no-text-layer, corrupt/password-protected, and unicode/multilingual cases.
- [x] 10.3 Missing-lib degradation tests: simulate `ImportError` for pypdf /
  python-docx / python-pptx; assert `failed`/`partial` + warning, no raise.
- [x] 10.4 Chunker tests: sizes, overlap, boundaries (short, exact, very large),
  contiguous `ordinal`, and dropping empty/whitespace-only chunks.
- [x] 10.5 Embedding + retrieval tests with a stubbed `embed_texts` (deterministic
  vectors): assert L2-normalization, top_k ranking, embedding-unavailable fallback,
  and dimensionality-mismatch rebuild/fallback.
- [x] 10.6 sqlite-vec-present vs FTS5-fallback tests: vec path when loadable; forced
  load failure → FTS5 BM25 + warning, no startup crash; FTS5 absent → `LIKE` + warning.
- [x] 10.7 `POST /api/documents` endpoint tests: each format, 415 unsupported, 413
  oversized, empty-file warning, list/get/delete, 404 on missing, duplicate uploads.
- [x] 10.8 `POST /api/search` endpoint tests: documents-only offline (`used_web:false`),
  empty corpus, empty/whitespace query, `top_k` larger than results.
- [x] 10.9 RAG context-injection + citation tests (stubbed embedder + stubbed
  generate): numbered context block, citations array, token-budget truncation,
  `document_ids` scoping, no-match → empty citations + warning.
- [x] 10.10 Web-search provider tests with mocked HTTP: DuckDuckGo default online
  (`used_web:true`), keyed provider; offline/degradation paths (offline, missing key,
  provider unreachable/timeout) → local-only + warning, no network in CI.
- [x] 10.11 MCP client tests against a mocked/stub server: tools surfaced + results
  fed back; unreachable/misconfigured skipped with warning; missing-lib `ImportError`
  warning; offline → no connection attempted.
- [x] 10.12 Connectivity-probe tests (mocked transport): online/offline resolution,
  never-raises, TTL caching, and auto-mode flip across windows.
- [x] 10.13 Manual smoke checklist: upload each format → `ready`; offline search;
  RAG chat citations (with and without matches); offline/online web-search toggle;
  sqlite-vec-absent FTS5 fallback.
