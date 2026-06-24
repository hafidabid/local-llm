## Why

The platform can chat with local models but has no knowledge beyond the model's
weights. Users want to ground answers in their own documents (PDF, DOCX, PPTX,
Markdown) and, when online, in fresh web/tool results. This change adds document
ingestion, offline-capable semantic + keyword search, retrieval-augmented chat
with citations, and an online-only web-search + MCP tool layer — all degrading
gracefully so the app never crashes and stays fully usable offline.

## What Changes

- Add document ingestion: multipart upload, text extraction per format
  (pdf/docx/pptx/md/plain), token-based chunking with overlap, and persistence
  into the `documents` / `document_chunks` tables (owned by sqlite-persistence).
- Add `POST /api/documents`, `GET /api/documents`, `GET /api/documents/{id}`,
  `DELETE /api/documents/{id}` with an ingestion `status` lifecycle.
- Add semantic search using the registry's **local** embedding model and a
  `sqlite-vec` virtual table, with an FTS5 keyword fallback when sqlite-vec or
  the embedding model is unavailable. Fully offline.
- Add `POST /api/search` `{ query, sources, top_k }` over documents (and web when
  online), returning `{ results, used_web, warnings }`.
- Extend chat requests with `{ use_rag, document_ids? }`: retrieve relevant
  chunks, inject as context, return `citations: []` in the response.
- Add **online-only** pluggable web search (default DuckDuckGo, no API key;
  Tavily/Brave via settings) and an **MCP client** that connects to configured
  servers and surfaces their tools to the model.
- Own the global **connectivity mode** concept (`connectivity_mode`:
  `auto|online|offline`) with connectivity probing; any remote failure degrades
  with a surfaced warning, never a crash.
- Define settings keys consumed here: `connectivity_mode`, `search_provider`,
  `search_api_keys`, `mcp_servers`, `rag_enabled`, `embedding_model_id`.

Online-only capabilities (require online/reachable mode): web search and MCP
tool usage. Document ingestion, semantic/keyword search, and RAG chat all work
fully offline.

## Capabilities

### New Capabilities
- `document-ingestion`: upload, parse (pdf/docx/pptx/md/plain), chunk, store, and
  manage document records and their ingestion status.
- `semantic-search`: local-embedding + sqlite-vec vector search over document
  chunks with an FTS5 keyword fallback; `POST /api/search` over documents,
  offline-capable.
- `rag-chat`: `use_rag` retrieval, context injection into chat, and citations in
  responses.
- `web-search-mcp`: online-only pluggable web search (default DuckDuckGo) and MCP
  client tool exposure, with graceful offline degradation and warnings.

### Modified Capabilities
<!-- None: no existing main specs change requirements; chat extensions land in rag-chat. -->

## Impact

- New backend modules (new files only; existing `app/*` untouched by this change's
  contract): document parsing/chunking, embeddings, search (vector + FTS5),
  connectivity probing, web-search providers, MCP client.
- New/extended HTTP routes: `/api/documents*`, `/api/search`; chat request/response
  shape gains `use_rag`, `document_ids`, `citations`.
- New dependencies: `pypdf`, `python-docx`, `python-pptx`, `markdown` (or stdlib),
  `sqlite-vec`, `tiktoken` (or model tokenizer), an MCP client lib
  (`mcp` / `modelcontextprotocol`), `duckduckgo-search`/`httpx`. All optional libs
  degrade with warnings if missing.
- Depends on: `multi-model-backend` (embedding model in registry),
  `sqlite-persistence` (tables + settings store + `app/db.py`),
  `device-token-telemetry` (optional). Owns the connectivity-mode contract
  consumed by `react-chat-frontend`.
