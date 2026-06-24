## ADDED Requirements

### Requirement: Local embedding generation
The system SHALL generate embeddings for document chunks and queries using the
registry's local embedding model (resolved from the `embedding_model_id` setting,
`role: "embedding"`), via an `embed_texts` abstraction that tries MLX then
sentence-transformers, with all model imports lazy and all vectors L2-normalized.

#### Scenario: Embed chunks at index time
- **WHEN** a document is ingested and the embedding model is available
- **THEN** the system computes a normalized embedding vector for each chunk and
  stores it for vector search

#### Scenario: Embedding model unavailable
- **WHEN** no embedding model is loadable (missing model or library)
- **THEN** the system does NOT raise, records a warning, and continues with the
  keyword (FTS5) search path

#### Scenario: Embedding model not yet downloaded
- **WHEN** the configured embedding model has not been downloaded (e.g. offline and
  weights absent)
- **THEN** the system does NOT raise, records a warning, and falls back to the
  keyword (FTS5) search path so search still works

### Requirement: Vector search via sqlite-vec with availability detection
The system SHALL detect `sqlite-vec` availability on startup, and when both
sqlite-vec and embeddings are available, maintain a `sqlite-vec` virtual table of
chunk vectors and rank results by cosine similarity for `POST /api/search`.

#### Scenario: Vector search returns ranked chunks
- **WHEN** sqlite-vec and embeddings are available and a client `POST`s a query to
  `/api/search` with `sources: ["documents"]`
- **THEN** the system embeds the query and returns the top_k most similar chunks
  ordered by similarity score

#### Scenario: sqlite-vec extension fails to load
- **WHEN** the `sqlite-vec` extension cannot be loaded at startup
- **THEN** the system logs a warning, sets vector search disabled, and does NOT
  crash startup

#### Scenario: Embedding dimensionality mismatch
- **WHEN** stored chunk vectors were built with a different embedding model/dim than
  the active embedding model
- **THEN** the system detects the mismatch and either rebuilds the vec table or
  falls back to FTS5 keyword search with a warning, never returning corrupt results

### Requirement: FTS5 keyword fallback
The system SHALL maintain an FTS5 keyword index over chunk text and SHALL use it
(BM25 ranking) for search whenever vector search is unavailable (no sqlite-vec, no
embeddings, or empty vector index), adding a warning that keyword fallback is in
use. If FTS5 is also unavailable, the system SHALL fall back to a `LIKE` scan with
a warning rather than failing.

#### Scenario: Keyword fallback when vector search is unavailable
- **WHEN** vector search is disabled and a client `POST`s a query to `/api/search`
  with `sources: ["documents"]`
- **THEN** the system returns top_k results ranked by FTS5 keyword relevance
- **AND** includes a `warnings` entry indicating keyword fallback is active

#### Scenario: LIKE last-resort fallback when FTS5 is unavailable
- **WHEN** both vector search and FTS5 are unavailable and a documents search is
  requested
- **THEN** the system performs a SQL `LIKE` scan over chunk text, returns matching
  results, and adds a `warnings` entry rather than failing the request

### Requirement: Document search endpoint
The system SHALL provide `POST /api/search` accepting `{ query, sources, top_k }`
and returning `{ results: [{ source, title, snippet, score, citation }],
used_web, warnings }`, restricted to `sources: ["documents"]` for fully offline
operation.

#### Scenario: Search over documents offline
- **WHEN** the app is offline and a client `POST`s `{ query, sources:
  ["documents"], top_k: 5 }`
- **THEN** the system returns up to 5 document results with `used_web: false`
- **AND** never requires network access to produce them

#### Scenario: Empty corpus
- **WHEN** a search is requested but no documents have been indexed
- **THEN** the system returns an empty `results` array with `used_web: false` and
  does not error

#### Scenario: Empty or whitespace-only query
- **WHEN** a client `POST`s `/api/search` with an empty or whitespace-only `query`
- **THEN** the system responds with HTTP 422 (or an empty `results` array) and does
  NOT crash or run an unbounded scan

#### Scenario: top_k larger than available results
- **WHEN** a client requests `top_k` greater than the number of indexed chunks
- **THEN** the system returns all available results (fewer than `top_k`) without
  error and without padding the response
