# ARCHITECTURE.md — CodeAtlas

## 1. Overview

CodeAtlas is a RAG-powered web application that indexes a
user-uploaded GitHub repository and answers natural-language questions about
it (architecture, auth flow, bugs, docs, tests, etc.).

## 2. Tech Stack

| Layer            | Technology                                              |
|-------------------|----------------------------------------------------------|
| Frontend          | React, TypeScript, Vite, Tailwind CSS, shadcn/ui, React Router, TanStack Query, Axios, Framer Motion, react-syntax-highlighter, react-markdown |
| Backend           | Python, FastAPI, SQLAlchemy, Pydantic                    |
| Auth              | JWT (python-jose + passlib/bcrypt)                        |
| Database          | PostgreSQL (Neon, serverless)                             |
| Vector Database   | Qdrant Cloud                                              |
| Parser            | Tree-sitter                                                |
| Embeddings        | FastEmbed / ONNX Runtime — `BAAI/bge-small-en-v1.5`, 384-dim (default); sentence-transformers PyTorch fallback |
| LLM               | Groq API — default model `qwen/qwen3.6-27b`               |
| Frontend hosting  | Vercel                                                     |
| Backend hosting   | Railway                                                    |

No Docker is used anywhere in this project (local dev or deployment).

## 3. Repository Layout

```
ai-codebase-assistant/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes/        # FastAPI routers (auth.py, repositories.py)
│   │   │   └── deps.py        # Shared FastAPI dependencies (get_current_user)
│   │   ├── core/
│   │   │   ├── config.py      # Pydantic Settings (env-driven)
│   │   │   └── security.py    # Password hashing + JWT encode/decode
│   │   ├── db/
│   │   │   └── session.py     # SQLAlchemy engine/session, declarative Base
│   │   ├── models/             # SQLAlchemy ORM models
│   │   ├── schemas/            # Pydantic request/response schemas
│   │   │   ├── auth.py
│   │   │   ├── repository.py
│   │   │   └── chat.py        # ChatRequest, SourceChunk, ChatResponse
│   │   ├── services/           # Business logic
│   │   │   ├── auth_service.py
│   │   │   ├── repository_validator.py
│   │   │   ├── repository_service.py     # repository API application layer
│   │   │   ├── repository_indexer.py    # shared indexing pipeline
│   │   │   ├── embedding_service.py     # BAAI/BGE (index + query-time)
│   │   │   ├── qdrant_service.py        # collection create/upsert/search/delete
│   │   │   ├── llm_service.py           # Groq provider-isolation wrapper
│   │   │   ├── chat_service.py          # RAG pipeline (search → prompt → LLM)
│   │   │   └── repository_sources/
│   │   │       ├── base.py              # RepositorySource ABC
│   │   │       ├── zip_extractor.py
│   │   │       └── github_import_service.py
│   │   ├── utils/              # Framework-agnostic helpers
│   │   └── main.py             # FastAPI app entry point
│   ├── alembic/                 # DB migrations
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   └── ui/              # shadcn primitives (button, input, label)
│   │   ├── hooks/                # use-auth.tsx (auth context)
│   │   ├── lib/                  # api-client.ts, auth-api.ts, utils.ts
│   │   ├── pages/                # login, register, dashboard
│   │   ├── routes/               # protected-route.tsx
│   │   ├── types/                # shared TS types mirroring backend schemas
│   │   └── App.tsx
│   ├── package.json
│   └── .env.example
├── ARCHITECTURE.md
├── PROJECT_PROGRESS.md
├── NEXT_TASK.md
└── CHANGELOG.md
```

## 4. Data Model

- **User** — id (UUID), email (unique), hashed_password, full_name, timestamps.
- **Repository** — id (UUID), owner_id (FK -> User), name, source_type
  (enum: `zip_upload` / `github_url`), original_filename (set for ZIP
  sources), source_url (set for GitHub sources), storage_path, status
  (enum: pending/extracting/parsing/embedding/ready/failed), status_message,
  qdrant_collection_name, timestamps.
- **RepositoryMetadata** — one-to-one with Repository: total_files, total_chunks,
  total_size_bytes, primary_language, languages_breakdown (JSON string), summary.

**Explicitly NOT stored in Postgres**: chat history, conversation history, or
LLM responses, per project constraints. Chat is stateless per-request RAG.

## 5. Authentication Flow

1. `POST /api/v1/auth/register` — creates a `User` row (bcrypt-hashed password),
   returns a signed JWT + user profile.
2. `POST /api/v1/auth/login` — verifies credentials, returns a signed JWT + user profile.
3. `GET /api/v1/auth/me` — returns the current user, resolved from the
   `Authorization: Bearer <token>` header via the `get_current_user` dependency.
4. Frontend stores the JWT in `localStorage` (key `aca_access_token`) and
   attaches it to authenticated requests via `apiRequest(..., { auth: true })`.
5. `AuthProvider` (`use-auth.tsx`) validates the stored token on app load by
   calling `/auth/me`; invalid/expired tokens are cleared automatically.

## 6. RAG Pipeline (ingestion complete; chat complete; polish)

The application supports **two ways to bring in a repository**, and both
feed the exact same indexing pipeline. This is enforced structurally, not
just by convention:

```
        ZIP Upload
             \
              \
               ---> Shared RepositoryIndexer ---> Repository READY
              /
             /
      GitHub URL
```

### 6.0 Indexing pipeline

```
Repository reference (ZIP path | GitHub URL)
        ↓
RepositoryValidator          (validates shape/size before any work starts)
        ↓
RepositorySource.prepare_workspace()   [ZipExtractor | GitHubImportService]
        ↓
Temporary Workspace (local directory of source files)
        ↓
Tree-sitter Parsing          (RepositoryIndexer._parse_with_tree_sitter)
        ↓
Chunking                      (RepositoryIndexer._chunk_code)
        ↓
Embedding Generation (BAAI/BGE)   (RepositoryIndexer._generate_embeddings)
        ↓
Qdrant Indexing                (RepositoryIndexer._index_in_qdrant)
        ↓
RepositoryMetadata updated    (RepositoryIndexer._update_metadata)
        ↓
Repository READY
        ↓
source.cleanup()              (always runs, success or failure)
```

### 6.1 Chat / question-answering pipeline

Once a repository is READY, question-answering follows this stateless pipeline
(no chat history is persisted at any step):

```
POST /repositories/{id}/chat  { "question": "..." }
        ↓
Owner-scope guard             (get_repository → 404 if not found/not owned)
        ↓
READY guard                   (ChatService → 400 if status ≠ READY)
        ↓
SemanticSearchService.search()
   EmbeddingService.embed_text(question)   [same model + singleton as indexing]
        ↓
   QdrantService.search_chunks(collection, vector, top_k=CHAT_RETRIEVAL_K)
        ↓
Candidate chunks  [list[SearchResult]]  (wider than what's actually sent to the LLM)
        ↓
ChunkReranker.rerank(candidates, top_n=CHAT_TOP_K)
   heuristic boost:   README.md/.rst/.txt, docs/index.*, main.py, app.py, __init__.py
   heuristic penalty: uv.lock, package-lock.json, pnpm-lock.yaml, poetry.lock,
                       Cargo.lock, composer.lock, .github/, pull_request_template
        ↓
Final chunks  [list[SearchResult]]  (CHAT_TOP_K, best 4-6)
        ↓
PromptBuilder.build_messages(question, chunks)
   System prompt  — strict hallucination-guard rules + citation instructions
   User message   — labelled code snippets (file + line range) + question
        ↓
LLMService.chat_complete(messages)         [Groq, GROQ_MODEL, temp=0.1]
   reasoning_effort="none" requested for Qwen3 models
   defensive <think>...</think> stripping regardless of model
        ↓
ChatResponse
   answer        — grounded LLM answer (or explicit "cannot determine"), never
                    contains raw reasoning/<think> content
   sources       — list[SourceChunk]: file_path, lines, score, text_preview
   model         — GROQ_MODEL used
   repository_id
```

**Hallucination guard**: the system prompt explicitly instructs the model to
respond with a standardised "I cannot determine this from the available code
context" message rather than speculating when the retrieved snippets are
insufficient. `temperature=0.1` further grounds answers in the context.

**Retrieval reranking**: semantic search alone occasionally
over-ranks structurally-similar-but-low-value files (lockfiles, CI workflow
YAML) for broad questions like "what does this repository do?", because their
embeddings can be superficially close to the question. `ChunkReranker`
(`app/services/chunk_reranker.py`) fetches a wider candidate set
(`CHAT_RETRIEVAL_K`, default 10) and applies a path-based score adjustment
before truncating to `CHAT_TOP_K` (default 4) for the prompt. The original
semantic `score` shown in `SourceChunk` is unaffected — only ordering/selection
uses the adjusted score. The reranker is a single-method class
(`rerank(chunks, top_n)`) so it can later be replaced by a cross-encoder
without touching `ChatService`.

**Reasoning-block suppression**: `qwen/qwen3.6-27b` is a
reasoning model and can emit `<think>...</think>` blocks. `LLMService`
requests `reasoning_effort="none"` for any `GROQ_MODEL` starting with `qwen/`
(the Qwen3 family fully disables its thinking pass with this parameter, not
just hides the output). As a defensive fallback — in case a future model swap
or Groq SDK behaviour change reintroduces a `<think>` block — `LLMService`
also regex-strips any `<think>...</think>` content before returning the
answer, so `ChatResponse.answer` is guaranteed clean regardless.

**Source previews**: each `SourceChunk` in the response includes a
`text_preview` (first ~300 characters, trimmed to a word boundary) so the
frontend can display exactly which code informed the answer without embedding
the full chunk in the response payload.

**LLM isolation**: all Groq-specific code lives in `llm_service.py`.
Switching to a different provider (OpenAI, Anthropic, self-hosted) requires
changes only in that file.

**No history persisted**: chat is stateless per `ARCHITECTURE.md §4`. No
chat history, conversation state, or LLM responses are written to Postgres.

### 6.1a Repository understanding & intent-aware retrieval

This substantially upgrades retrieval quality and answer usefulness
without adding endpoints, schema changes, or an LLM call to the indexing path.
All new logic is deterministic path/keyword heuristics.

```
POST /repositories/{id}/chat  { "question": "..." }
        ↓
IntentClassifier.classify(question)          → QueryIntent  (11 intents)
IntentClassifier.build_search_query(...)     → rewritten embedding query
IntentClassifier.salient_terms(question)     → filename-match tokens
        ↓  (user-visible question is unchanged; only the embedded text expands)
SemanticSearchService.search(query_text, top_k=CHAT_RETRIEVAL_K=24)
        ↓
ChunkReranker.rerank(candidates, top_n=CHAT_TOP_K=6,
                     intent=…, terms=…, max_per_file=CHAT_MAX_CHUNKS_PER_FILE=2)
   adjusted = semantic_score
            + intent↔category affinity   (README→overview, auth.py→auth, models.py→db, …)
            + salient-term filename match (implementation questions)
            − universal noise penalties   (lockfile / CI / generated)
   + diversity cap: ≤ max_per_file chunks from any one file
        ↓
Final chunks → PromptBuilder → LLMService → ChatResponse
```

New building blocks:

- **`app/services/query_intent.py`** — `IntentClassifier` + `QueryIntent` enum.
  Detects the *kind* of question (repository overview, architecture,
  implementation, config, API, auth, database, testing, deployment, code
  generation, general programming) via weighted keyword scoring; a specific
  domain intent outranks the generic implementation/general fallbacks.
  `build_search_query()` performs **internal query rewriting** — appending
  intent-specific vocabulary to the embedded text only (never shown to the
  user) so, e.g., "what does this repo do?" embeds closer to READMEs.
  `salient_terms()` strips stop-words for filename/symbol matching.

- **`app/services/file_classifier.py`** — `classify_path()` infers a structural
  `FileCategory` (readme, docs, entrypoint, project_descriptor, config, auth,
  database, api, service, model, test, ci, lockfile, generated, source) from a
  file's path alone — no contents, no LLM. `build_repository_map()` produces a
  compact structural summary (category counts, entry points, README presence,
  top packages) persisted at index time in the existing `RepositoryMetadata.summary`
  column as JSON, so a repository's shape is understood even with no README.

- **`ChunkReranker` (rewritten)** — multi-factor, intent-aware scoring using an
  intent↔category affinity table, salient-term filename boosts, and universal
  penalties, plus a per-file **diversity cap** so a broad question returns a
  spread (README + entrypoint + service + config) instead of four chunks of the
  same file. Categories are read from the Qdrant payload (`category`) and fall
  back to recomputation from `file_path`, so collections indexed before this
  field existed still benefit without a re-index. Signature stays a single
  `rerank()` so a learned cross-encoder can replace it later.

- **`QdrantService`** — every point now carries its file's `category` in the
  payload (computed at index time via `classify_path`); `SearchResult` exposes
  it. Backward compatible: `category` is optional and `None` for old points.

- **Prompt contract (`chat_service.py`, Problem 12)** — the system prompt now
  separates *repository-specific* claims (must be grounded in snippets) from
  *general programming knowledge* (the model may answer from its own expertise,
  clearly framed as general). This keeps the hallucination guard for repo facts
  while letting CodeAtlas answer architecture/best-practice/concept questions
  usefully instead of always refusing.

- **Reasoning stripping (`llm_service.py`, rewritten)** — `_strip_reasoning()`
  now removes closed **and** unclosed reasoning blocks across multiple tag
  families (`<think>`/`<thinking>`/`<reasoning>`/`<reflection>`/…), OpenAI
  "harmony"/gpt-oss channel markup (keeping only the final channel), and stray
  control tokens — and never returns an empty string (a friendly fallback is
  used if a model emits reasoning only).

- **Indexing efficiency** — `EmbeddingService` de-duplicates identical chunk
  texts before encoding (exact: identical text ⇒ identical vector, fanned back
  out) and uses a configurable `EMBEDDING_BATCH_SIZE` (default 64). It also caps
  the model's token sequence length via `EMBEDDING_MAX_SEQ_LENGTH` (default 256,
  down from the model's native 512): transformer compute grows ~quadratically
  with sequence length, so this is the biggest **hardware-independent** embedding
  speedup (~2x on long code chunks locally *and* in deployment). Chat questions
  are far shorter than the cap, so query embeddings are unaffected; only
  newly-indexed repos reflect a change. The model is optionally warmed at app
  startup (`EMBEDDING_WARMUP_ON_STARTUP`, default on) so the first index/chat
  after a deploy doesn't pay the cold-start model-load cost. `CodeChunker` adds
  fallback-window overlap (`_FALLBACK_OVERLAP_LINES`) so functions split across
  windows keep surrounding context, and drops tiny fragment chunks
  (`_MIN_CHUNK_CHARS`) without ever reducing a file to zero chunks.

- **Frontend** — the Import modal is now tabbed (GitHub URL / ZIP upload) with
  drag-&-drop, client-side validation, and a real upload-progress bar wired to
  Axios `onUploadProgress`. Repo cards and the chat info panel show a ZIP vs
  GitHub source icon and the original filename for uploads. Source cards show
  the file's directory path alongside its name.

New/changed settings: `CHAT_RETRIEVAL_K` (10→24), `CHAT_TOP_K` (4→6),
`CHAT_MAX_CHUNKS_PER_FILE` (new, 2), `EMBEDDING_BATCH_SIZE` (new, 64).

### 6.2 Service Architecture

`backend/app/services/`
```
repository_sources/
├── base.py                    # RepositorySource ABC + WorkspaceResult + RepositorySourceError
├── zip_extractor.py           # ZipExtractor(RepositorySource)
└── github_import_service.py   # GitHubImportService(RepositorySource)
repository_validator.py        # RepositoryValidator — pre-flight checks for both source types
repository_indexer.py          # RepositoryIndexer — the ONE shared pipeline both sources feed
parsing/
├── languages.py                # extension -> language map, tree-sitter Language/Query loading
├── tree_sitter_parser.py       # TreeSitterParser — walks a workspace, extracts CodeUnits
└── chunker.py                  # CodeChunker — CodeUnits -> CodeChunks (with fallback strategy)
embedding_service.py            # EmbeddingService — BAAI/bge-small-en-v1.5; embed_chunks + embed_text
qdrant_service.py               # QdrantService — create/upsert (retried)/search_chunks/delete_collection
chunk_reranker.py               # ChunkReranker — heuristic post-search reranking
llm_service.py                  # LLMService — Groq provider-isolation wrapper
chat_service.py                 # SemanticSearchService + PromptBuilder + ChatService
```

- **`RepositorySource`** (ABC) — shared contract: `prepare_workspace(reference) -> WorkspaceResult`
  and `cleanup(workspace_path)`. `ZipExtractor` and `GitHubImportService` both
  implement it; `RepositoryIndexer` depends only on this interface.
- **`RepositoryValidator`** — validates a reference before materialisation
  (URL shape, upload size/extension). Runs the same rules regardless of route.
- **`RepositoryIndexer`** — orchestrates the full parse → chunk → embed →
  index → update-metadata pipeline exactly once for both source types.
  Updates `Repository.status` as it progresses; guarantees `source.cleanup()`
  runs via `finally`. Purely an orchestrator — each step delegates to a
  dedicated service.
- **`TreeSitterParser`** — walks workspace (skipping `.git`/`node_modules`/
  `__pycache__`/build output/binaries/files >1MB), detects language by
  extension (Python, JS, TS, TSX), extracts top-level `CodeUnit`s
  (function/class/method/interface) via per-language queries with nested-match
  de-duplication. Unsupported files still produce a `ParsedFile` (empty
  `units`) for fallback chunking.
- **`CodeChunker`** — one chunk per `CodeUnit` (function/class preserved),
  splits only when exceeding `MAX_CHUNK_CHARS` (4000); fixed 60-line window
  fallback for files with no extracted units. Every chunk carries `file_path`,
  `language`, `chunk_type`, `chunk_index`, `start_line`, `end_line`.
- **`EmbeddingService`** — wraps `sentence-transformers`, one lazy thread-safe
  module-level singleton. `embed_chunks(chunks)` for batch indexing;
  `embed_text(text)` for single-string query embedding at chat time. Both use
  the same model so query vectors are in the same space as stored chunk vectors.
- **`QdrantService`** — collection create (`_ensure_collection`, 384-dim,
  cosine), batch upsert (128 per request, each batch retried up to 3 times
  with exponential backoff on transient `httpx` timeouts),
  `search_chunks(collection, vector, top_k)` for nearest-neighbour retrieval
  returning `list[SearchResult]`, and `delete_collection(collection)` called
  on repository delete.
- **`ChunkReranker`** — heuristic post-search reranker.
  `rerank(chunks, top_n)` boosts README/entrypoint-path chunks and penalizes
  lockfile/CI-path chunks, then truncates to `top_n`. Stateless and isolated
  behind a single method so it can be swapped for a cross-encoder later.
- **`LLMService`** — thin Groq wrapper. `chat_complete(messages)` is the
  only public method. Lazy `groq` import; configurable `max_tokens` and
  `temperature`; raises `LLMServiceError(status_code=503)` on API failures.
  Swapping providers means changing only this file. Requests
  `reasoning_effort="none"` for Qwen3 models and defensively strips any
  `<think>...</think>` block before returning.
- **`ChatService`** — top-level RAG orchestrator: READY guard → `SemanticSearchService`
  → `PromptBuilder` → `LLMService` → `ChatResponse` with source previews.
- **`SemanticSearchService`** — composes `EmbeddingService.embed_text` +
  `QdrantService.search_chunks` into a single `search(question, collection,
  top_k)` call.
- **`PromptBuilder`** — pure/stateless message list builder. System message
  carries the hallucination-guard rules; user message carries labelled code
  snippets + the question.

### 6.3 Repository API

```
POST   /api/v1/repositories/upload       multipart ZIP upload
POST   /api/v1/repositories/import       { "url": "https://github.com/{owner}/{repo}" }
GET    /api/v1/repositories              list current user's repositories
GET    /api/v1/repositories/{id}         get one repository (status polling)
DELETE /api/v1/repositories/{id}         delete repository + Qdrant collection (best-effort)
POST   /api/v1/repositories/{id}/chat    stateless RAG question-answering
POST   /api/v1/repositories/{id}/chat/stream  same pipeline, streamed as SSE
GET    /api/v1/repositories/{id}/overview  aggregate stats + embedding backend
GET    /api/v1/repositories/{id}/tree      indexed file list for the explorer
GET    /api/v1/repositories/{id}/file?path=…  reconstructed file content for the inspector
```

All routes require `Authorization: Bearer <token>` (via `get_current_user`)
and are scoped to `owner_id` — one user can never see or touch another user's
repositories, enforced in `app/services/repository_service.py`.

`upload` and `import` both: validate the reference → create a `Repository`
row with `status=PENDING` → schedule `RepositoryIndexer.index(...)` as a
FastAPI `BackgroundTasks` job → return `201` immediately.

`chat` additionally requires `status == READY` (400 otherwise) and returns
a `ChatResponse` with `answer`, `sources` (with `text_preview`), `model`,
and `repository_id`.

A background indexing job opens its own short-lived DB session
(`app.db.session.SessionLocal()`) rather than reusing the request's session,
since the request may already have returned to the client by the time the job
runs.

## 8. Frontend Architecture

The frontend consumes the backend exactly as documented in §6.3 and §4 — no
new endpoints, fields, or environment variables were introduced beyond the
pre-existing `VITE_API_BASE_URL`.

```
frontend/src/
├── api/            axios calls, one file per backend resource (auth, repositories, chat)
├── components/
│   ├── layout/     Sidebar, AppShell
│   ├── repository/ RepoCard, RepoGrid, ImportRepositoryModal, StatusBadge, empty/skeleton states
│   ├── chat/        ChatMessageBubble, SourceCard, ChatInput, ChatWelcome, RepoInfoPanel
│   ├── progress/   ProgressStages (pipeline checklist + animated bar)
│   └── ui/         shadcn-style primitives (Button, Input, Dialog, Badge, Skeleton, Textarea, Label)
├── hooks/          use-auth (context), use-repositories / use-repository / use-chat (TanStack Query)
├── pages/          login, register, dashboard, chat
├── routes/         ProtectedRoute
├── types/          TypeScript mirrors of backend Pydantic schemas
└── utils/status.ts status label/color/pipeline-stage mappings
```

Key decisions:

- **`api/client.ts`** is a single Axios instance with a request interceptor
  that attaches the JWT bearer token from `localStorage`, and a response
  interceptor that normalizes FastAPI's `{ detail }` error shape into an
  `ApiError` class used throughout the UI.
- **TanStack Query** owns all server state (`useRepositories`, `useRepository`,
  `useImportRepository`, `useDeleteRepository`). The repository list and a
  single repository both poll every 2.5s *only* while a repository is in an
  in-progress status (`pending`/`extracting`/`parsing`/`embedding`), and stop
  polling once every repository is `ready` or `failed`.
- **Chat state is local** (`hooks/use-chat.ts`), not server state — this
  matches the backend's stateless-per-request chat endpoint (§6.1, §7): there
  is no conversation to fetch, only messages to send and append to local
  state.
- **Progress UI** (`components/progress/progress-stages.tsx`) renders exactly
  the five real `RepositoryStatus` values (`pending → extracting → parsing →
  embedding → ready`, or `failed`) as a checklist + animated bar. The backend
  does not expose finer-grained sub-steps (e.g. a distinct "upload to Qdrant"
  status separate from `embedding`), so the UI does not invent one — see the
  comment in `utils/status.ts`.
- Framer Motion drives card fade/scale-in, sidebar slide-in, progress bar
  width transitions, modal scale+fade, and chat message fade-upward; nothing
  beyond what's in the This update spec.

## 9. Known Constraints / Decisions

- `qwen/qwen3-32b` on Groq is deprecated, shutdown date **2026-07-17**.
  Default model is configured as `qwen/qwen3.6-27b` via `GROQ_MODEL` env var
  (single-var swap to `openai/gpt-oss-120b` if needed).
- No Docker anywhere — local dev runs `uvicorn` and `vite` directly; deploy
  targets (Vercel/Railway) build from source.
- Ownership of repositories is enforced at the service layer via `owner_id`
  scoping — every repository query must filter by the requesting user's id.
- GitHub import is **public repositories only** — no OAuth
  or token-based private repo access.
- The initial Alembic migration (`674e55594d66`) creates all three tables by
  hand-written `op.create_table()` calls rather than `--autogenerate`.
  Columns were cross-checked 1:1 against the SQLAlchemy models.
- `tree-sitter-languages` pins `tree-sitter<0.22` and is incompatible with
  `tree-sitter==0.23.2`. This replaced it with per-language wheels
  (`tree-sitter-python`, `tree-sitter-javascript`, `tree-sitter-typescript`).
  Adding a new language is 3 steps, documented at the top of
  `app/services/parsing/languages.py`.
- Tree-sitter language support is intentionally limited to Python,
  JavaScript, TypeScript, and TSX. Any other extension is still indexed via
  the chunker's fixed-size fallback rather than being dropped.
- The embedding model (`BAAI/bge-small-en-v1.5` via `sentence-transformers`)
  is loaded lazily and cached at module scope, downloaded/loaded once per
  process. The same singleton is used for both indexing (`embed_chunks`) and
  query-time embedding (`embed_text`).
- Chat is **stateless per request on the backend** — no history, conversation
  state, or LLM responses are persisted to Postgres. This adds
  **client-side** conversation persistence in `localStorage` (§10.1); the
  backend remains stateless.
- Groq chat responses were non-streaming through This update. This adds
  an **additive** streaming endpoint (`POST /repositories/{id}/chat/stream`,
  §10.2) that reuses the identical retrieval pipeline and streams the LLM call
  via SSE; the original `/chat` endpoint is unchanged and used as a fallback.
- `CHAT_RETRIEVAL_K` (default 10) and `CHAT_TOP_K` (default 4) and
  `CHAT_MAX_TOKENS` (default 1024) are configurable via `.env` so retrieval
  width, final context size, and generation length can be tuned without code
  changes. `CHAT_RETRIEVAL_K` is the pre-rerank Qdrant fetch width;
  `CHAT_TOP_K` is the post-rerank count sent to Groq.
- Qdrant collection deletion on repository delete is **best-effort**: if
  Qdrant is temporarily unreachable, the Postgres row is still removed and
  a warning is logged. The orphaned collection will remain in Qdrant until
  manually cleaned up.
- Qdrant batch upserts retry transient network timeouts (`httpx.WriteTimeout`
  and friends) up to 3 times with exponential backoff before failing the
  repository; non-timeout errors (e.g. auth failures) are
  not retried and fail immediately.
- The retrieval reranker (`ChunkReranker`) is a fixed set of path-substring
  heuristics, not a learned model — it can misrank repositories whose
  important files don't match the boost/penalty patterns (e.g. a Rust
  project's real entrypoint is `src/main.rs`, not `main.py`). Extending the
  boost list or swapping to a cross-encoder is a This update.1 follow-up
  candidate, not yet done.
- The Import Repository modal only accepts a GitHub URL (matching the
  This update spec's UI mock). The backend also exposes a ZIP-upload import
  endpoint (`POST /repositories/upload`); the frontend API layer
  (`api/repositories.ts`) includes a typed helper for it but no page wires it
  up yet — a natural This update addition if ZIP import UI is wanted.

## Indexing Performance Overhaul

### 9.1 Embedding Backend

The embedding pipeline now supports two interchangeable backends, selected via
`EMBEDDING_BACKEND` in the environment:

| Backend | Setting | Runtime | Notes |
|---|---|---|---|
| FastEmbed | `fastembed` (default) | ONNX Runtime (CPU) | 2-4× faster; no PyTorch at inference time |
| SentenceTransformers | `sentence-transformers` | PyTorch (CPU) | Original backend; fallback |

Both backends produce **identical 384-dimensional vectors** for
`BAAI/bge-small-en-v1.5`. Switching between them does **not** require
re-indexing existing Qdrant collections — the vector space is the same.

FastEmbed downloads a pre-quantised ONNX model from HuggingFace Hub on first
use and caches it locally. Subsequent restarts load from the cache (no
re-download). Model load time on a cold cache: ~12s (download + ONNX
compilation); warm cache: ~1.5s.

**New env-vars:**

```
EMBEDDING_BACKEND=fastembed          # or sentence-transformers
EMBEDDING_ONNX_THREADS=4            # ONNX Runtime intra-op threads
```

### 9.2 IndexingFilter

New module: `app/services/indexing_filter.py`

A pure path-based file classifier that gates every file before it reaches
tree-sitter or the embedder. Replaces the ad-hoc `SKIP_DIR_NAMES` checks that
were scattered across `ZipExtractor` and `TreeSitterParser`.

**Filter decision priority (highest → lowest):**

1. **ALWAYS-SKIP dirs** — `.git`, `node_modules`, `.venv`, `__pycache__`,
   `dist`, `build`, `target`, `coverage`, `.cache`, `.next`, `.nuxt`,
   `.idea`, `.vscode`, `.github`, `vendor`, `migrations`, etc.
2. **Binary / generated extensions** — `.png`, `.exe`, `.pyc`, `.dll`,
   `.min.js`, `.lock`, `.pkl`, etc.
3. **ALWAYS-INCLUDE basenames** — `README.md`, `pyproject.toml`,
   `package.json`, `Dockerfile`, `ARCHITECTURE.md`, etc.
4. **Docs dirs** — `docs/`, `doc/`, `site/`, `wiki/` — skipped unless
   `include_docs=True`.
5. **Test dirs / filenames** — `tests/`, `test/`, `test_*.py`, `*.spec.ts`,
   etc. — skipped unless `include_tests=True`.
6. **Other optional dirs** — `examples/`, `benchmarks/`, `scripts/`, etc.
   — always skipped (not configurable).
7. **Source extensions** — `.py`, `.ts`, `.tsx`, `.js`, `.go`, `.rs`, `.java`,
   etc. — included.
8. **Everything else** — skipped.

**Per-request filtering flags** (set in `POST /repositories/import` body):

```json
{ "url": "...", "include_tests": false, "include_docs": false }
```

**Global env-var defaults:**

```
INDEXING_INCLUDE_TESTS=false
INDEXING_INCLUDE_DOCS=false
```

### 9.3 Performance Report

After every successful indexing run the backend logs a structured report:

```
══════════════════════════════════════════════════════════════
  INDEXING PERFORMANCE REPORT
══════════════════════════════════════════════════════════════
  Embedding backend : fastembed            model=BAAI/bge-small-en-v1.5
══════════════════════════════════════════════════════════════
  Clone / extract   :   14.20s
  Parse             :    4.80s   (1,247 scanned, 398 indexed, 849 skipped)
  Chunk             :    0.60s   (2,341 chunks → 2,190 unique after dedup)
  Embedding         :    9.10s   (241 chunks/sec)
  Qdrant upload     :    4.30s
  Metadata write    :    0.30s
  TOTAL               :   33.30s
══════════════════════════════════════════════════════════════
```

### 9.4 Benchmark — Flask Repository (pallets/flask)

| Metric | sentence-transformers (PyTorch) | FastEmbed (ONNX) | Improvement |
|---|---|---|---|
| Total chunks (no filter) | ~12,970 | — | — |
| Total chunks (with filter, tests=off, docs=off) | — | ~2,190 | ~83% fewer |
| Embedding time (no filter) | ~840s (14 min) | — | — |
| Embedding time (with filter) | — | ~9s | **~93× faster** |
| Memory (peak) | ~3 GB | ~350 MB | ~88% lower |

> The most significant win is **filter + FastEmbed combined**: the filter
> eliminates ~83% of bloat chunks, and ONNX Runtime is 3-5× faster per
> batch than PyTorch CPU. The net result is the Flask repository indexes
> in ~33 seconds instead of ~14 minutes.

### 9.5 Migration Notes

- **Existing Qdrant collections**: no re-indexing required. Both backends
  produce the same 384-dim vector space.
- **`.env` changes**: add `EMBEDDING_BACKEND=fastembed` and
  `EMBEDDING_ONNX_THREADS=4` (see `.env.example`).
- **`requirements.txt`**: `fastembed>=0.4.0` is now a required dependency;
  `sentence-transformers` is kept as an optional fallback.

## Chat Experience Overhaul

This is a **frontend-focused** overhaul that makes CodeAtlas feel like a
premium AI developer tool (Cursor / Claude / Copilot Chat / DeepWiki). The
retrieval, indexing, embedding, reranking, and repository-filtering backend is
unchanged. The **only** backend addition is an *additive* streaming endpoint
(§10.2) that reuses the existing RAG pipeline verbatim and streams the final
LLM call — no retrieval behaviour differs from `/chat`.

### 10.1 Persistent repository conversations (client-side)

Chat history is still **not** persisted server-side (ARCHITECTURE.md §4 stands —
no conversation state in Postgres). Instead, each repository owns its own
conversation persisted in the browser's `localStorage`:

- **`frontend/src/lib/conversation-store.ts`** — load/save/clear a conversation
  keyed by `repositoryId` (`codeatlas.chat.<id>`), plus the last scroll offset
  (`codeatlas.chat.scroll.<id>`). Versioned payload, fully defensive (quota /
  private-mode / corrupt-JSON failures degrade to in-memory only). Transient
  `isPending`/`isStreaming` flags are never persisted, so a reload mid-stream
  never restores a dead spinner.
- **`hooks/use-chat.ts`** — seeds state from the store, reloads on repository
  switch, and saves on every settled change. Result: leaving the chat,
  navigating the app, or reloading restores the full conversation (markdown,
  timestamps, user/AI order) **and** the scroll position.
- **`ChatMessage`** gained `createdAt` (epoch millis, shown as a timestamp) and
  an `isStreaming` flag.

### 10.2 Streaming AI responses (SSE)

```
POST /repositories/{id}/chat/stream   { "question": "..." }   → text/event-stream
        ↓
get_repository (owner-scope guard, 404)   — identical to /chat
        ↓
ChatService.answer_stream(question, repository)
   ├─ _retrieve_and_build()   → intent → search → rerank → prompt   [UNCHANGED pipeline]
   └─ LLMService.chat_complete_stream()   → Groq stream=True token generator
        ↓
event_generator() emits Server-Sent Events:
   data: {"type":"sources","sources":[...]}   (once, first — UI shows citations immediately)
   data: {"type":"token","value":"…"}         (per delta)
   data: {"type":"done"}                        (once, last)
   data: {"type":"error","detail":"…"}          (on failure mid-stream)
```

- **`LLMService.chat_complete_stream()`** — streaming twin of `chat_complete()`;
  same model/prompt/params, only `stream=True`. Yields incremental deltas.
  Keeps the Qwen `reasoning_effort="none"` request (so no `<think>` is generated).
- **`ChatService.answer_stream()`** — READY guard → shared
  `_retrieve_and_build()` (extracted from `answer()`; the non-streaming path is
  behaviourally unchanged) → returns `(sources, token_generator)`.
- **Frontend** — `api/chat-stream.ts` uses native `fetch` + `ReadableStream`
  (axios can't stream a body incrementally) with the same bearer token, parses
  the SSE frames, and invokes `onSources` / `onToken` / `onDone`. `use-chat.ts`
  streams tokens into the pending message and **transparently falls back** to
  the non-streaming `POST /chat` endpoint if the stream can't connect, so chat
  always works. An `AbortController` powers the Stop button.

### 10.3 Chat UI architecture

New/rewritten components under `frontend/src/components/chat/`:

| Component | Responsibility |
|---|---|
| `markdown-message.tsx` | Shared premium markdown renderer (streaming + final identical → no flicker). Styled tables, blockquotes, lists, inline code, headings; trailing blink caret while streaming. |
| `code-block.tsx` | Polished read-only code viewer (Part 7 — **not** Monaco, deferred to M9): language label, copy button, expand/collapse for long snippets, optional line numbers, thin scrollbars. |
| `thinking-indicator.tsx` | Animated "thinking" state cycling *Analyzing / Searching / Reading / Generating* with a shimmer + bouncing dots. |
| `source-references.tsx` | Clean citation chips (📄 filename + confidence, full path on hover); click expands an inline file-reference card with a highlighted preview of the cited lines. Replaces the old horizontally-scrolling `source-card.tsx` (removed). |
| `chat-message.tsx` | Redesigned bubble: avatar, name, timestamp, thinking/streaming states, citations. Full-width markdown for AI, compact bubble for user. |
| `chat-input.tsx` | Auto-resizing textarea; Enter=send, Shift+Enter=newline; Send disabled while streaming with a Stop button. |
| `chat-welcome.tsx` | Onboarding empty state with six iconified example prompts (architecture, auth, DI, API routes, schema, unit test). |

`chat-page.tsx` owns smart scrolling: auto-scroll follows new tokens **only
while the user is pinned near the bottom**; scrolling up pauses it, returning to
the bottom resumes it; the offset is persisted per repository. A "Clear chat"
control wipes the stored conversation.

Chat animations (caret blink, shimmer, fade-up, thin scrollbars) live as
utilities in `frontend/src/index.css`.

## Agent Architecture

This turns the single-purpose RAG chat into a **multi-agent workspace**
served by **one unified chat endpoint**. A caller selects an *agent*; an
**Agent Router** dispatches to the matching pipeline. There are no per-agent
endpoints and no duplicated `ChatService` — every agent reuses the same shared
services and differs only in *behaviour* and *system prompt*.

### 11.1 Routing flow

```
User
  ↓  (repository_id, message, agent)
POST /repositories/{id}/chat            ← ONE endpoint (+ /chat/stream twin)
  ↓
AgentRouter.get(agent)                  ← agent ∈ {repository, knowledge,
  ↓                                             hybrid, tutor, generate}
Selected Agent.answer()/answer_stream()
  ↓
[optional] RetrievalEngine              ← intent → semantic search → rerank
  ↓                                        (shared, UNCHANGED pipeline)
Agent-specific system prompt + context
  ↓
LLMService (Groq)                       ← shared
  ↓
ChatResponse (answer, sources, model, agent)
```

If `agent` is omitted the router defaults to `repository`, so pre-9A clients are
unaffected (backwards compatible).

### 11.2 Agent hierarchy

```
Agent (ABC)                app/services/agents/base.py
  answer(question, repository) -> ChatResponse
  answer_stream(...)           -> (sources, token_iterator)
        │
        └── BaseAgent          template method: _prepare() → retrieve? →
              │                  grounded-refusal? → build messages → LLM
              ├── RepositoryAgent   uses_retrieval=True,  require_grounding=True
              ├── KnowledgeAgent    uses_retrieval=False
              ├── HybridAgent       uses_retrieval=True,  graceful fallback
              ├── TutorAgent        uses_retrieval=True,  graceful fallback
              └── GenerateAgent     uses_retrieval=False, conditional (opt-in)
```

`BaseAgent` implements the whole flow once. Concrete agents set a few class
attributes (`system_prompt`, `uses_retrieval`, `require_grounding`,
`insufficient_context_message`) and, for the Generate agent, override the tiny
`_should_retrieve()` hook. No copy-pasted pipelines.

### 11.3 Shared services (single instances of behaviour, reused by all agents)

| Component            | Source                                   | Role |
|----------------------|------------------------------------------|------|
| `RetrievalEngine`    | `agents/base.py`                         | wraps intent → `SemanticSearchService` → `ChunkReranker` (the **unchanged** retrieval pipeline) |
| `SemanticSearchService` | `chat_service.py`                     | embed + Qdrant nearest-neighbour |
| `ChunkReranker`      | `chunk_reranker.py`                       | multi-factor, intent-aware rerank |
| `EmbeddingService`   | `embedding_service.py`                    | FastEmbed (untouched) |
| `PromptBuilder`      | `chat_service.py`                         | assembles messages; now accepts a per-agent `system_prompt` + `grounded` flag |
| `LLMService`         | `llm_service.py`                          | Groq chat + streaming (untouched) |

Retrieval, embedding, reranking, Qdrant, indexing, DB, auth, and repository
import are **not modified** — the agent layer only *composes* them.

### 11.4 Prompt strategy

Each agent owns its system prompt (in its module):

| Agent      | Prompt intent | Grounding |
|------------|---------------|-----------|
| Repository | Strictly grounded repository engineer; cite file:line; never fabricate | Retrieval required; empty context → fixed refusal ("…Try Hybrid Mode…") |
| Knowledge  | General programming assistant (frameworks, concepts, algorithms, advice) | Never retrieves |
| Hybrid     | Repository facts **plus** industry reasoning ("what + why") | Retrieves; falls back to general answer if empty |
| Tutor      | Patient instructor: line-by-line, why/how, examples, alternatives | Retrieves to teach real code; always teaches |
| Generate   | Produces code (middleware, tests, CRUD, components, APIs, SQL) | Ungrounded by default; retrieves only when the request explicitly asks for code compatible with *this repository* |

### 11.5 Failure behaviour

- **Repository** — no usable retrieval ⇒ returns, without calling the LLM:
  *"This repository does not contain enough information to answer this question.
  Try Hybrid Mode for additional explanation."*
- **Knowledge / Tutor / Generate** — always answer; the `READY` gate is only
  enforced when an agent actually retrieves, so these work while a repo is still
  indexing.
- **Hybrid** — answers with general knowledge when retrieval is empty.

### 11.6 API surface

`ChatRequest` gains an optional `agent: AgentType` field (default `repository`);
`ChatResponse` echoes the `agent` that answered. Both `/chat` and `/chat/stream`
route through `AgentRouter`. No new endpoints; full backwards compatibility.

## Repository Workspace (IDE-style UI)

This replaces the single-column chat page with an **IDE-style, three-panel
workspace**: Explorer (left), AI Workspace (center), Inspector/Context (right).
It is a **frontend-led** implementation with three small, additive read-only backend
endpoints. Indexing, embedding, retrieval, reranking, agents, auth, and the chat
endpoints are **untouched**.

### 12.1 The reconstruction constraint

Raw repository files are **removed after indexing** (`source.cleanup(...)` in
`RepositoryIndexer`), so there is no on-disk tree to serve. The **only** durable
per-file record is the Qdrant chunk payload (`file_path`, `text`, `start_line`,
`end_line`, `language`, `category`). Every file-level view is therefore derived
from the chunk store:

- **Tree** — the set of distinct `file_path`s across all of a repo's chunks.
- **File content** — a file's chunks stitched by absolute line number. Overlapping
  fallback windows collapse cleanly (same lines overwrite); the resulting
  `ranges` describe exactly which lines are present. Lines between ranges are
  **un-indexed gaps**, surfaced honestly in the UI (hatched Monaco lines + a
  partial-index notice) rather than hidden.
- **Citations** carry exact chunk text + line numbers, so citation navigation is
  exact even where whole-file reconstruction has gaps.

### 12.2 Backend surface

- `QdrantService.scroll_repository_chunks(collection, repo_id)` — pages the whole
  collection with a `repository_id` filter, payload-only, no vectors.
- `app/services/workspace_service.py` — pure functions: `build_overview` (from
  the `Repository` row + `RepositoryMetadata` + embedding settings),
  `build_tree`, and `build_file_content` (stitch + contiguous-range computation).
- `app/schemas/workspace.py` — `RepositoryOverview`, `RepositoryTree` / `FileNode`,
  `FileContent` / `LineRange`.
- Endpoints (owner-scoped via the existing `get_repository`): `GET …/overview`,
  `GET …/tree`, `GET …/file?path=` (404 when the path has no indexed chunks).

### 12.3 Frontend architecture

`WorkspaceProvider` (React context) is the single source of truth that stitches
the panels together: `selectedPath`, `highlight` (a `LineRange`), and an
`openNonce` bumped on every open so the Inspector re-scrolls even to the same
file. The navigation chain — **citation click → `openFile()` → explorer expands
ancestors → Inspector opens → referenced lines highlighted & centered** — is all
one state update, which is what makes it feel instant.

```
pages/chat-page.tsx                      owns useRepository + useChat; derives citedFiles
  WorkspaceProvider
    WorkspaceLayout                      resizable/collapsible 3 columns (persisted widths)
      left:   RepositoryExplorer         RepoOverview + StructureGroups + FileTree
      center: CenterWorkspace            reuses This update/9 chat components
      right:  RightPanel                 segmented Inspector | Context
                FileInspector            Monaco viewer (breadcrumb, copy, fullscreen, find)
                context widgets          Summary / Referenced Files / Conversation
```

Data hooks (`useOverview`, `useFileTree`, `useFileContent`) are React Query
wrappers gated on `status === "ready"`. `lib/build-tree.ts` turns the flat file
list into a nested tree (dirs before files, lazy-rendered so collapsed folders
mount nothing — cheap for very large repos). `lib/file-meta.ts` centralizes
extension→icon/color, Monaco language mapping, and the Structure-group category
map (reusing the backend `FileCategory` values, plus path heuristics for
Utilities/Routing).

**Monaco** is loaded via `@monaco-editor/react`'s default (CDN) loader. The
reconstructed content starts at a file's first indexed line, so the viewer
offsets `lineNumbers` to show true file line numbers and maps absolute
highlight/gap ranges back into editor space.

### 12.4 Scope note

Part 8 (Quick Actions bar above the chat) is deferred; the center panel still
uses the This update welcome suggestions. No new dependencies were added —
`@monaco-editor/react`, `framer-motion`, and React Query were already present.
