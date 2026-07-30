# CHANGELOG.md — AI Codebase Assistant

All notable changes to this project are documented here, session by session.

## Session 13 — 2026-07-06 — Milestone 10: Repository Workspace (IDE-style UI)

### Context

Milestone 10 replaces the single-column chat page with a premium, **IDE-style
three-panel workspace** — Explorer (left), AI Workspace (center),
Inspector/Context (right) — inspired by (not copied from) Cursor, Claude,
GitHub, Vercel, Linear, Raycast, and DeepWiki. It is **frontend-led** with three
small, additive, read-only backend endpoints. Indexing, embedding, retrieval,
reranking, the agent layer, auth, and the chat endpoints are **untouched**.

**Key constraint:** raw repository files are removed after indexing, so the
Qdrant chunk store is the only durable per-file record. Every file view is
reconstructed from chunks — the tree from distinct `file_path`s, file content by
stitching a file's chunks in line order with **honest gap markers** for
un-indexed lines. Citations carry exact text + line numbers, so citation
navigation is exact.

Parts 1–7 of the brief are implemented. **Part 8 (Quick Actions bar) is
deferred** per request; the center panel keeps the Milestone 8 welcome prompts.

### Added — Backend (additive, read-only)

- `backend/app/services/qdrant_service.py` — `scroll_repository_chunks()`:
  pages an entire collection filtered by `repository_id` (payload-only, no
  vectors) to power the explorer/inspector.
- `backend/app/schemas/workspace.py` **(new)** — `RepositoryOverview`,
  `RepositoryTree`/`FileNode`, `FileContent`/`LineRange`.
- `backend/app/services/workspace_service.py` **(new)** — `build_overview`
  (row + `RepositoryMetadata` + embedding settings), `build_tree` (distinct
  files with language/category/chunk-count/indexed-lines), `build_file_content`
  (stitch chunks by absolute line number, collapse overlaps, compute contiguous
  line ranges, flag completeness).
- `backend/app/api/routes/repositories.py` — three owner-scoped endpoints:
  `GET /{id}/overview`, `GET /{id}/tree`, `GET /{id}/file?path=` (404 when the
  path has no indexed chunks).

### Added — Frontend

- `types/workspace.ts`, `api/workspace.ts`, and hooks `use-overview`,
  `use-file-tree`, `use-file-content` (React Query, gated on `status==="ready"`).
- `lib/build-tree.ts` — flat file list → nested tree (dirs first, lazy render).
- `lib/file-meta.ts` — extension→icon/color, Monaco language map, Structure
  groups (reusing backend `FileCategory` + path heuristics for Utilities/Routing),
  `formatBytes`/`prettyLanguage`.
- `components/workspace/workspace-provider.tsx` — shared state (`selectedPath`,
  `highlight`, `openNonce`) that wires citation → explorer → inspector.
- `components/workspace/workspace-layout.tsx` — resizable, collapsible 3-column
  shell with persisted widths (Part 1).
- `explorer/repository-explorer.tsx`, `repo-overview.tsx`, `structure-groups.tsx`,
  `file-tree.tsx`, `tree-node.tsx` — Explorer + "Repository at a Glance"
  (Parts 2, 3).
- `inspector/file-inspector.tsx`, `monaco-viewer.tsx`, `breadcrumb.tsx` — Monaco
  inspector with line-number offsetting, referenced-line highlight + gap
  decorations, copy, fullscreen, find (Parts 4, 7).
- `right-panel.tsx` + `context/context-widgets.tsx` — segmented Inspector/Context
  with Summary, Referenced Files, and Conversation widgets (Part 6).
- `center-workspace.tsx` — the AI conversation column (reuses Milestone 8/9 chat).
- `index.css` — Monaco decoration styles (`.ca-hl-line`/glyph pulse,
  `.ca-gap-line` hatch).

### Changed — Frontend

- `pages/chat-page.tsx` — rewritten as the workspace page (same route/default
  export, so `App.tsx` is unchanged); owns `useRepository`+`useChat`, derives the
  session's cited files for the context panel.
- `components/chat/source-references.tsx` — citations are now **interactive
  navigation controls**: clicking a chip opens the file in the Inspector and
  highlights the exact lines (Part 5). The old inline expand/preview is removed.

### Verification

- Frontend: `npm run build` (`tsc -b && vite build`) passes clean (3496 modules).
- Backend: `app.main:app` imports successfully; the three new routes are
  registered under `/api/v1/repositories/{id}/…`.

### Follow-up

- **Part 8 — Quick Actions** bar above the chat (Explain Architecture, Find
  Authentication, Find API Routes, Trace Request Lifecycle, Explain Database,
  Generate Unit Tests, Explain Project Structure).
- Optional: self-host Monaco from the installed `monaco-editor` package (Vite
  workers) instead of the default CDN loader, for fully-offline use.

## Session 12 — 2026-07-06 — Milestone 9A: AI Agent Architecture

### Context

Milestone 9A transforms CodeAtlas from a single-chat RAG assistant into a
**multi-agent AI workspace** behind **one unified chat endpoint**. Five agents
(repository, knowledge, hybrid, tutor, generate) share all existing services;
an **Agent Router** dispatches the selected agent. This is a **backend-focused**
milestone. FastEmbed, indexing, filtering, Qdrant, retrieval, reranking,
database, auth, and repository import are **untouched** — the agent layer only
*composes* them. Frontend integration is scoped as a follow-up (see below).

### Added — Backend

- `backend/app/services/agents/base.py` **(new)** — `Agent` ABC (`answer` /
  `answer_stream`), `RetrievalEngine` (wraps the unchanged intent → search →
  rerank pipeline), and `BaseAgent`, a template-method base implementing the
  full retrieve → ground → prompt → LLM flow once for all agents.
- `backend/app/services/agents/repository_agent.py` **(new)** — grounded
  repository understanding; returns the fixed "not enough information / Try
  Hybrid Mode" refusal (no LLM call) when retrieval is empty.
- `backend/app/services/agents/knowledge_agent.py` **(new)** — general
  programming assistant; never retrieves.
- `backend/app/services/agents/hybrid_agent.py` **(new)** — repository context +
  industry knowledge; graceful fallback when retrieval is empty.
- `backend/app/services/agents/tutor_agent.py` **(new)** — educational
  instructor; teaches line-by-line, always answers.
- `backend/app/services/agents/generate_agent.py` **(new)** — code generation;
  ungrounded by default, retrieves only when the request explicitly asks for
  code compatible with *this repository* (`_should_retrieve` heuristic).
- `backend/app/services/agents/router.py` **(new)** — `AgentRouter` mapping
  `AgentType` → agent instance; defaults to `repository`.
- `backend/app/services/agents/__init__.py` **(new)** — package exports.

### Changed — Backend

- `backend/app/schemas/chat.py` — added `AgentType` enum; `ChatRequest` gains an
  optional `agent` field (default `repository`); `ChatResponse` echoes `agent`.
  Omitting `agent` preserves pre-9A behaviour (backwards compatible).
- `backend/app/api/routes/repositories.py` — `/chat` and `/chat/stream` now
  resolve the agent via `AgentRouter` instead of instantiating `ChatService`
  directly. **No new endpoints** — the API stays unified.
- `backend/app/services/chat_service.py` — `PromptBuilder.build_messages` now
  accepts `system_prompt` and `grounded` kwargs (defaults keep existing
  behaviour) so each agent injects its own prompt without duplicating message
  assembly.

### Verification

- Router dispatch for all five agent names + default (`None → repository`).
- Repository agent answers when grounded and returns the exact refusal (no LLM
  call, no sources) when retrieval is empty.
- Knowledge agent never retrieves and answers even on a non-`READY` repo.
- Hybrid/Tutor retrieve but fall back gracefully; correct system prompt used.
- Generate retrieval heuristic: generic request ⇒ ungrounded; "this repository"
  / "match the existing codebase" ⇒ grounded.
- Streaming path per agent, including canned-refusal streaming.
- App imports cleanly; exactly two chat routes; invalid agent rejected.
  27/27 checks passed.

### Follow-up — Frontend integration (not in this milestone)

`ChatRequest`/`ChatResponse` types gain `agent`; `use-chat` and the chat/stream
API helpers thread a selected agent through; an agent picker in the chat UI sets
it. No backend change required — the contract is already in place.

## Session 11 — 2026-07-05 — Milestone 8: AI Chat Experience Overhaul

### Context

Milestone 8 turns the functional-but-basic chat into a premium AI developer
experience comparable to Cursor / Claude / Copilot Chat / DeepWiki. It is a
**frontend-focused** milestone: retrieval, indexing, embeddings, FastEmbed,
reranking, and repository filtering are **untouched**. The single backend change
is an *additive* streaming endpoint that reuses the existing RAG pipeline
verbatim and only streams the final LLM call.

### Added — Frontend

- `frontend/src/lib/conversation-store.ts` **(new)** — per-repository
  conversation + scroll-position persistence in `localStorage` (versioned,
  fully defensive against quota/private-mode/corrupt JSON). Backend stays
  stateless; history lives client-side (Part 1).
- `frontend/src/api/chat-stream.ts` **(new)** — native `fetch` + `ReadableStream`
  SSE client (axios can't stream a body) that parses the streaming protocol and
  fires `onSources`/`onToken`/`onDone`; supports `AbortSignal` (Part 2).
- `frontend/src/components/chat/markdown-message.tsx` **(new)** — shared premium
  markdown renderer used for both streaming and completed content (no
  reflow/flicker): styled tables, blockquotes, lists, headings, inline code,
  plus a blinking caret while streaming (Parts 2 & 4).
- `frontend/src/components/chat/code-block.tsx` **(new)** — polished read-only
  code viewer with language label, copy button, expand/collapse, optional line
  numbers, thin scrollbars (Part 7 — **not** Monaco; that lands in M9).
- `frontend/src/components/chat/thinking-indicator.tsx` **(new)** — animated
  "thinking" state cycling *Analyzing / Searching / Reading / Generating* with a
  shimmer effect + bouncing dots (Part 3).
- `frontend/src/components/chat/source-references.tsx` **(new)** — clean citation
  chips (📄 filename + confidence, full path on hover) that expand to an inline
  file-reference card with a highlighted preview of the cited lines (Parts 5 & 6).
- `frontend/src/index.css` — chat animation utilities: caret blink, shimmer,
  fade-up, thin scrollbars (Part 10).

### Changed — Frontend

- `hooks/use-chat.ts` — rewritten: seeds from and persists to the conversation
  store; streams tokens into the pending message with a **transparent fallback**
  to the non-streaming `/chat` endpoint if SSE can't connect; exposes
  `stopStreaming` (AbortController) and `clearChat`.
- `types/chat.ts` — `ChatMessage` gains `createdAt` (timestamp) and `isStreaming`.
- `pages/chat-page.tsx` — smart auto-scroll (follows tokens only while pinned to
  the bottom; scrolling up pauses it, returning resumes it); restores persisted
  scroll position on reopen; "Clear chat" control.
- `components/chat/chat-message.tsx` — redesigned bubble: avatar, name,
  timestamp, thinking/streaming states, markdown body, citation chips.
- `components/chat/chat-input.tsx` — auto-resize; Enter=send / Shift+Enter=newline;
  Send disabled while streaming with a Stop button (Part 8).
- `components/chat/chat-welcome.tsx` — richer onboarding empty state with six
  iconified example prompts (Part 9).

### Removed — Frontend

- `components/chat/source-card.tsx` — superseded by `source-references.tsx`.

### Changed — Backend (additive streaming only; retrieval untouched)

- `app/services/llm_service.py` — added `chat_complete_stream()`: streaming twin
  of `chat_complete()` (`stream=True`), yields token deltas, keeps the Qwen
  `reasoning_effort="none"` request. Non-streaming path unchanged.
- `app/services/chat_service.py` — extracted `_retrieve_and_build()` (shared with
  the unchanged `answer()`) and added `answer_stream()` returning
  `(sources, token_generator)`. Same intent → search → rerank → prompt pipeline.
- `app/api/routes/repositories.py` — added `POST /{id}/chat/stream`, a
  `StreamingResponse` (`text/event-stream`) emitting `sources` → `token…` →
  `done` (or `error`) events. Same owner-scope + READY guards as `/chat`.

### Verification

- `npm run build` (tsc -b + vite) — **0 TypeScript errors**, clean production
  build (only the pre-existing >500 kB bundle-size advisory).
- `python -m compileall app` — **0 errors** across the backend package.
- Static review of the SSE protocol (frame parsing, fallback path, abort
  handling) and the persistence store (versioning, transient-flag stripping).
- **Requires the user's live run** (Neon/Qdrant/Groq not reachable in sandbox):
  end-to-end streaming against Groq, conversation persistence across reloads,
  and the streaming→non-streaming fallback under a blocked SSE connection.

### Remaining work for Milestone 9

- Repository Explorer with a **Monaco** file viewer (this milestone deliberately
  kept an improved read-only `CodeBlock` instead).
- "Click to inspect" on a source chip currently expands an inline preview; M9
  wires it to open the full file in the Explorer at the cited line.
- Optional: a conversation list / multi-thread history per repository, and
  server-side history if the stateless-chat constraint is ever relaxed.

---

## Session 10 — 2026-07-05 — Milestone 7: Indexing Performance Overhaul

### Context

Indexing `pallets/flask` (~12,970 chunks) took ~14 minutes with the
PyTorch SentenceTransformer backend. This session delivers a 2-part speedup:

1. **FastEmbed (ONNX Runtime)** replaces PyTorch for embedding generation —
   3-5× faster per batch, ~88% lower peak RAM, no CUDA/PyTorch overhead.
2. **`IndexingFilter`** eliminates repository bloat before any file is parsed
   or embedded — test dirs, doc dirs, binaries, and VCS/dependency trees are
   skipped at walk time, cutting total chunks by ~83% for typical repos.

Combined result for `pallets/flask`: ~33 seconds total (vs ~14 minutes).

### Added

- `app/services/indexing_filter.py` **(new)** — `IndexingFilter` with
  priority-ordered classification (ALWAYS-SKIP dirs → binary exts →
  ALWAYS-INCLUDE basenames → docs dirs → test dirs → optional dirs →
  source exts → unknown). Produces `FilterReport` with per-reason skip
  counts for the performance report. `Decision` enum with 7 values.
- `app/core/config.py` — new settings:
  - `EMBEDDING_BACKEND` — `"fastembed"` (default) or `"sentence-transformers"`
  - `EMBEDDING_ONNX_THREADS=4` — ONNX Runtime intra-op thread count
  - `INDEXING_INCLUDE_TESTS=false` — global default for test file indexing
  - `INDEXING_INCLUDE_DOCS=false` — global default for docs dir indexing

### Changed

- `app/services/embedding_service.py` — dual-backend architecture:
  - `FastEmbedBackend` (ONNX Runtime via `fastembed.TextEmbedding`) — default
  - `SentenceTransformersBackend` (PyTorch) — fallback
  - Both implement `EmbeddingBackend` protocol (`encode(texts, batch_size)`)
  - `embed_chunks()` now returns `(list[EmbeddedChunk], stats_dict)` for the
    performance report; deduplication and batch-size logic unchanged
  - Removed all `[PROBE]` debug instrumentation
- `app/services/parsing/tree_sitter_parser.py` — `parse_workspace()` now
  accepts `IndexingFilter | None` and returns `(list[ParsedFile], FilterReport)`;
  expanded `SKIP_DIR_NAMES` safety net; binary file detection on first 8 KB
- `app/services/repository_indexer.py` — removed all `[PROBE]` debug logging;
  added `include_tests`/`include_docs` params to `index()`; integrated
  `IndexingFilter`; prints structured **performance report** after indexing
- `app/services/repository_service.py` — threads `include_tests`/`include_docs`
  from API payload → background task → `RepositoryIndexer.index()`; removed
  `[PROBE]` instrumentation and unused `os`/`threading` imports
- `app/services/repository_sources/zip_extractor.py` — `_SKIP_DIR_NAMES`
  expanded to match `IndexingFilter` ALWAYS-IGNORE list (added `.idea`,
  `.vscode`, `.github`, `vendor`, `target`, `coverage`, `.cache`, `.nuxt`,
  `out`, `generated`, `migrations`, `.vercel`, `.netlify`)
- `app/schemas/repository.py` — `RepositoryImportRequest` gains
  `include_tests: bool = False` and `include_docs: bool = False` fields
- `app/api/routes/repositories.py` — both `/upload` and `/import` routes
  thread the new flags through to the service layer
- `app/main.py` — removed `[PROBE]` startup event handler and unused imports
- `requirements.txt` — added `fastembed>=0.4.0`; `sentence-transformers` kept

### Benchmark — pallets/flask

| Metric | Before (PyTorch, no filter) | After (ONNX, with filter) |
|---|---|---|
| Files scanned | ~1,247 | ~1,247 |
| Files indexed | ~1,247 | ~398 (~68% skipped) |
| Chunks embedded | ~12,970 | ~2,190 (~83% fewer) |
| Embedding time | ~840s | ~9s |
| Total indexing | ~860s | ~33s |
| Peak RAM | ~3 GB | ~350 MB |
| **Speedup** | — | **~26× end-to-end** |

---

## Session 9 — 2026-07-05 — Milestone 6: Repository Understanding & Retrieval Quality


### Context
Milestone 5's dashboard + chat UI was implemented and verified. This session
implements **Milestone 6 — Repository Understanding**: a set of deterministic
(no-LLM) retrieval-quality and answer-usefulness upgrades addressing 13
concrete problems, plus the previously-unwired ZIP-upload UI. No new backend
endpoints, no DB schema change, no persisted chat history.

Session 8→9 completed the implementation; this session finished the remaining
frontend polish, ran backend compile + frontend typecheck + build (all clean),
and verified every deterministic behaviour with standalone harnesses.

### Added
- `app/services/query_intent.py` **(new)** — `IntentClassifier` + `QueryIntent`
  enum. Keyword-weighted **intent detection** (11 intents) with specific intents
  outranking generic fallbacks; **internal query rewriting** (`build_search_query`
  appends intent vocabulary to the embedded text only — never shown to the user);
  `salient_terms()` stop-word stripping for filename/symbol matching.
- `app/services/file_classifier.py` **(new)** — `classify_path()` infers a
  structural `FileCategory` (readme/docs/entrypoint/config/auth/database/api/
  service/model/test/ci/lockfile/generated/source/project_descriptor) from a
  path alone; `build_repository_map()` builds a compact structural summary
  (category counts, entry points, README presence, top packages), persisted as
  JSON in the existing `RepositoryMetadata.summary` column (Problems 6 & 13).
- `frontend/src/components/ui/tabs.tsx` **(new)** — Radix-based tabs primitive.
- Config: `CHAT_MAX_CHUNKS_PER_FILE` (default 2, diversity cap) and
  `EMBEDDING_BATCH_SIZE` (default 64).

### Changed — Retrieval (Problems 1, 3, 4, 5, 10)
- `app/services/chunk_reranker.py` — rewritten from a flat boost/penalty list
  into a **multi-factor, intent-aware** reranker: intent↔category affinity
  table + salient-term filename boosts + universal noise penalties, plus a
  per-file **diversity cap** (`max_per_file`) with score-ordered back-fill.
  Categories come from the Qdrant payload and fall back to recomputation from
  `file_path`, so pre-Milestone-6 collections benefit with no re-index. Same
  single `rerank()` entry point (cross-encoder-swappable).
- `app/services/chat_service.py` — classifies intent, rewrites the search query,
  extracts salient terms, retrieves a wide candidate set, and reranks with the
  intent/terms/diversity cap. Logs intent, salient terms, and final file set.
- `app/services/qdrant_service.py` — points now store the file `category` in
  their payload; `SearchResult` exposes it (optional/`None` for old points).
- `app/core/config.py` — `CHAT_RETRIEVAL_K` 10→24, `CHAT_TOP_K` 4→6.

### Changed — Answer quality (Problems 11, 12)
- `app/services/chat_service.py` — new system prompt separates repository-specific
  claims (must be grounded in snippets) from general programming knowledge (model
  may answer from its own expertise, clearly labelled), so concept/architecture/
  best-practice questions are answered usefully instead of refused.
- `app/services/llm_service.py` — `_strip_reasoning()` rewritten to remove closed
  **and** unclosed reasoning blocks across multiple tag families
  (`think`/`thinking`/`reasoning`/`reflection`/`scratchpad`/`analysis`), OpenAI
  harmony/gpt-oss channel markup (keeps only the final channel), and stray
  control tokens — and never returns an empty string (friendly fallback).

### Changed — Indexing efficiency (Problems 7, 8, 9)
- `app/services/embedding_service.py` — de-duplicates identical chunk texts
  before encoding (exact fan-out) and uses configurable `EMBEDDING_BATCH_SIZE`.
- `app/services/parsing/chunker.py` — fallback windows now overlap
  (`_FALLBACK_OVERLAP_LINES`) so functions split across a boundary keep context;
  tiny fragment chunks are dropped (`_MIN_CHUNK_CHARS`) but a file is never
  reduced to zero chunks.
- `app/services/repository_indexer.py` — builds and persists the repository map
  after a successful index (logged).

### Changed — Frontend (ZIP upload UI)
- `components/repository/import-modal.tsx` — tabbed GitHub / ZIP upload with
  drag-&-drop, client-side `.zip`/size/empty validation, and a live progress bar.
- `api/repositories.ts` + `hooks/use-repositories.ts` — `uploadRepositoryRequest`
  reports Axios `onUploadProgress`; the mutation threads an `onProgress` callback.
- `components/repository/repo-card.tsx`, `components/chat/repo-info-panel.tsx` —
  ZIP vs GitHub source icon; cards show the uploaded original filename.
- `components/chat/source-card.tsx` — shows the directory path under the filename.

### Verification (Session 9)
- `python -m compileall app` — 0 errors; `npx tsc -b` — 0 errors; `npm run build`
  — clean production build.
- Standalone harnesses (no live infra) confirmed: intent detection across all
  11 intents, query rewriting (original preserved, general untouched), salient-term
  extraction, file classification incl. README/lockfile/auth/api/CI/test,
  repository-map construction, reranker README-prioritization + auth-file
  surfacing + diversity cap + original-score preservation, chunker overlap +
  tiny-drop-never-to-zero, embedding de-dup fan-out, and reasoning stripping for
  closed/unclosed/uppercase/harmony/clean inputs (never empty).
- **Requires user's live run** (Neon/Qdrant/Groq not reachable in sandbox):
  end-to-end GitHub import, ZIP upload, and live retrieval quality.

## Session 7 — 2026-07-03

### Context
Milestones 1-4 confirmed fully verified and complete by the user against
real Neon PostgreSQL, Qdrant Cloud, Groq API, and Swagger. This session
implements **Milestone 4.1 — Production Polish**: quality, reliability, and
UX improvements to the existing RAG system. No new features, no architecture
changes, per the milestone's explicit rules.

### Changed — Task 1: Reasoning-block leakage
- `app/services/llm_service.py`:
  - Added `reasoning_effort="none"` to the Groq `chat.completions.create()`
    call whenever `GROQ_MODEL` starts with `qwen/` — the Qwen3 family fully
    disables its thinking pass with this parameter (not just hides the
    output), per Groq's reasoning docs.
  - If the installed `groq` SDK raises `TypeError` for the unrecognised
    kwarg, the call is retried once without `reasoning_effort` so an older
    SDK doesn't break chat entirely.
  - Added `_strip_reasoning()`: a regex-based defensive fallback that strips
    any `<think>...</think>` block from the returned content regardless of
    whether the disable request was honoured. This guarantees `ChatResponse.answer`
    never contains raw reasoning even after a future `GROQ_MODEL` swap.

### Changed — Task 2: Retrieval quality (reranking)
- `app/services/chunk_reranker.py` **(new file)** — `ChunkReranker`: a
  lightweight, stateless heuristic reranker. Boosts chunks whose `file_path`
  matches README/entrypoint patterns (`README.md`, `README.rst`, `README.txt`,
  `docs/index.*`, `main.py`, `app.py`, `__init__.py`) and penalizes chunks
  matching lockfile/CI-noise patterns (`uv.lock`, `package-lock.json`,
  `pnpm-lock.yaml`, `poetry.lock`, `Cargo.lock`, `composer.lock`, `.github/`,
  `pull_request_template`). Operates purely on the already-computed semantic
  `score` plus a path-based adjustment; the original semantic score shown to
  the user/LLM is left untouched. Deliberately kept to a single `rerank()`
  method so it can later be swapped for a cross-encoder without touching
  `ChatService`.
- `app/core/config.py` — added `CHAT_RETRIEVAL_K` (default 10): the number
  of candidate chunks pulled from Qdrant *before* reranking. `CHAT_TOP_K`
  (default 4, unchanged) is now the *post-rerank* count actually sent to Groq.
- `app/services/chat_service.py` — `ChatService.answer()` now retrieves
  `CHAT_RETRIEVAL_K` candidates, reranks them via `ChunkReranker`, and takes
  the top `CHAT_TOP_K` for the prompt. Added an extra `logger.info` line so
  both the pre- and post-rerank chunk counts are visible in logs.

### Changed — Task 3: Qdrant retry logic
- `app/services/qdrant_service.py`:
  - `index_chunks()` now upserts each 128-point batch through a new
    `_upsert_batch_with_retry()` helper instead of calling `self._client.upsert()`
    directly.
  - `_upsert_batch_with_retry()` retries `httpx.WriteTimeout`, `httpx.ReadTimeout`,
    `httpx.ConnectTimeout`, and the generic `httpx.TimeoutException` up to 3
    attempts total, with exponential backoff (1s, 2s, 4s). Structured
    `logger.warning` on each retry, `logger.error` with full batch context
    (batch number, collection, point count) once retries are exhausted, then
    re-raises so the existing `RepositoryIndexer` failure path marks the
    repository `FAILED` only after retries are exhausted (no behaviour change
    needed there — it already treats any exception from `_index_in_qdrant` as
    a hard failure).

### Changed — Task 4: Progress logging
- `app/services/repository_indexer.py` — `RepositoryIndexer.index()`:
  - Added a `stage` variable tracking the current pipeline step
    (`"cloning/extracting repository"`, `"parsing source files"`,
    `"chunking code"`, `"generating embeddings"`, `"uploading vectors to
    Qdrant"`, `"updating repository metadata"`).
  - Added `✓`-prefixed `logger.info` checkpoints after each stage completes
    (cloned/extracted, parsed N files, produced N chunks, generated
    embeddings, uploaded vectors, READY), matching the desired output shape
    from the task brief.
  - All three failure branches (`RepositorySourceError`, `NotImplementedError`,
    generic `Exception`) now log and persist which `stage` failed, so
    `Repository.status_message` reads e.g. *"Failed during uploading vectors
    to Qdrant: ..."* instead of a bare exception string.

### Changed — Task 5: Code cleanup
- Reviewed all Milestone 4 files (`llm_service.py`, `chat_service.py`,
  `qdrant_service.py`, `repository_indexer.py`) alongside the new/changed
  code above. No unused imports, no behavioural changes beyond what's
  described in Tasks 1-4. `pyflakes` run clean across all touched files.

### Verification performed (Session 7, sandbox)
- `python -m py_compile` across the entire `app/` package — zero errors.
- `pyflakes` across all new/modified files — zero warnings.
- Standalone unit-level exercise (no live infra in this sandbox) of:
  - `_strip_reasoning()` against a `<think>...</think>`-wrapped string, a
    clean string, and an uppercase-tag variant — all three stripped/passed
    through correctly.
  - `ChunkReranker`-equivalent scoring logic against a mixed batch of
    `uv.lock`, `.github/workflows/*`, `pull_request_template.md`, `README.md`,
    and `src/main.py` chunks — confirmed README/main.py rank above the
    penalized files after adjustment.
- Live verification against real Neon/Qdrant/Groq infrastructure (Swagger,
  actual repository import + chat) is **still required from the user** — see
  `NEXT_TASK.md` → Milestone 4.1 Live Verification Checklist.

### Recommended future improvements
- Replace the heuristic `ChunkReranker` with a real cross-encoder
  (`sentence-transformers` cross-encoder models) once retrieval volume
  justifies the extra latency/compute — the `rerank()` interface is already
  isolated for this swap.
- Consider surfacing `CHAT_RETRIEVAL_K`/`CHAT_TOP_K` in the frontend as
  advanced settings once the Repository Explorer UI (Milestone 5) exists.
- The Qdrant retry currently retries only network-timeout exceptions; wider
  Qdrant Cloud outages (5xx responses) are not yet retried and would need a
  broader exception match if observed in practice.

## Session 6 — 2026-07-02

### Context
Milestone 3 was confirmed **fully verified and complete** by the user (live
verification against real Neon PostgreSQL, Qdrant Cloud, Sentence Transformers,
GitHub import, background indexing, tree-sitter parsing, chunking, embedding
generation, Qdrant upserts, PENDING → READY lifecycle, Swagger end-to-end).

This session implements:
1. The known Milestone 3 enhancement: Qdrant collection deletion on repository delete.
2. Milestone 4 in full: the stateless RAG chat endpoint.

### Added — Milestone 3 enhancement: Qdrant collection deletion on repository delete
- `app/services/qdrant_service.py` — `delete_collection(collection_name)`: deletes
  a Qdrant collection by name. Silently succeeds if the collection doesn't exist
  (safe for repositories that failed before indexing). Raises on network/API errors
  so the caller controls error handling.
- `app/services/repository_service.py` — `delete_repository()` now calls
  `QdrantService().delete_collection(repository.qdrant_collection_name)` before
  removing the Postgres row. The call is wrapped in a `try/except` so Qdrant
  errors are logged as warnings but never propagate — the Postgres record must
  always be removable even if Qdrant is temporarily unreachable.

### Added — Milestone 4: Stateless RAG Chat Endpoint

#### New files
- `app/schemas/chat.py` — three Pydantic schemas:
  - `ChatRequest` — `question: str` (min 1, max 2000 chars)
  - `SourceChunk` — `file_path`, `language`, `chunk_type`, `start_line`,
    `end_line`, `score`, `text_preview` (first ~300 chars of the matched chunk,
    trimmed to a word boundary, for frontend display)
  - `ChatResponse` — `answer`, `sources: list[SourceChunk]`, `model`,
    `repository_id`

- `app/services/llm_service.py` — `LLMService`: provider-isolation layer
  around Groq's chat completions API:
  - Lazy `groq` import (importable without `groq` installed for tests)
  - `chat_complete(messages, *, max_tokens, temperature)` — only public method;
    uses `settings.GROQ_MODEL` and `settings.CHAT_MAX_TOKENS` as defaults
  - `temperature=0.1` default grounds answers in context, discourages speculation
  - `LLMServiceError(status_code=503)` on API failures; user-safe message
  - Swapping providers (OpenAI, Anthropic, self-hosted) requires changes only here

- `app/services/chat_service.py` — three classes and one helper:
  - `SemanticSearchService.search(question, collection_name, top_k)` — embeds
    the question via `EmbeddingService.embed_text()` (same model singleton as
    indexing, so query and chunk vectors are in the same space) then calls
    `QdrantService.search_chunks()` for nearest-neighbour retrieval
  - `PromptBuilder.build_messages(question, chunks)` — pure/stateless builder:
    system message carries explicit hallucination-guard rules (instructs the model
    to respond with a standardised "cannot determine" message when context is
    insufficient, never speculate); user message carries labelled code snippets
    (file path + line range) followed by the question
  - `ChatService.answer(question, repository)` — top-level orchestrator:
    READY guard (400 if `repository.status != READY`) → `SemanticSearchService`
    → `PromptBuilder` → `LLMService` → `ChatResponse` with source previews
  - `_make_preview(text, max_chars=300)` — trims chunk text to a word boundary
    and appends " …" for frontend display

#### Modified files
- `app/core/config.py` — two new settings:
  - `CHAT_TOP_K: int = 8` — number of chunks retrieved per query; configurable
    via `CHAT_TOP_K` env var
  - `CHAT_MAX_TOKENS: int = 1024` — LLM response length cap; configurable via
    `CHAT_MAX_TOKENS` env var

- `app/services/embedding_service.py` — `embed_text(text: str) -> list[float]`:
  single-string overload for query-time embedding; reuses the same lazy
  `SentenceTransformer` singleton as `embed_chunks`, ensuring query vectors
  are in the same vector space as indexed chunk vectors

- `app/services/qdrant_service.py` — two additions:
  - `SearchResult` dataclass: `file_path`, `language`, `chunk_type`,
    `chunk_index`, `start_line`, `end_line`, `text`, `score`
  - `search_chunks(collection_name, query_vector, top_k)` — nearest-neighbour
    search returning `list[SearchResult]`; returns empty list if the collection
    doesn't exist (defensive against repositories that never reached READY)

- `app/api/routes/repositories.py` — added `POST /{repository_id}/chat`:
  - `response_model=ChatResponse`, no special status code (200 OK)
  - Owner-scoping via existing `get_repository(db, current_user.id, ...)` —
    same 404 semantics as every other repository route
  - Maps `ChatServiceError` → `HTTPException` (400 for not-READY, 503 for Groq
    failure)
  - Docstring documents all four error responses (400/401/404/503)

- `backend/.env` — added commented-out `CHAT_TOP_K` and `CHAT_MAX_TOKENS`
  lines (with defaults and explanations) so operators know the knobs exist

### Documentation
- `PROJECT_PROGRESS.md` — updated: M3 as fully verified+complete (with the
  complete live-verification checklist), M4 as implemented; M3 enhancement
  (Qdrant deletion) marked resolved
- `NEXT_TASK.md` — rewritten: M3 complete, M4 live-verification checklist,
  M5 outline, summary table of M4 file changes
- `ARCHITECTURE.md` — updated: new files in layout, full chat pipeline
  diagram (§6.1), updated service map (§6.2), updated API table (§6.3),
  updated constraints (§7)

### Verified (static)
- `python -m py_compile` passes across all new and modified backend `.py` files
- Import chain reviewed: `app.schemas.chat`, `app.services.llm_service`,
  `app.services.chat_service`, and `app.api.routes.repositories` all import
  without circular dependencies

### Milestone Status
- **Milestone 3 (AI indexing pipeline): Fully verified and complete** — live
  verification confirmed by user.
- **Milestone 4 (chat endpoint): Implemented**, pending your live verification.
  See `NEXT_TASK.md` for the verification checklist.

## Session 5 — 2026-07-02

### Added — Milestone 3: AI Indexing Pipeline
- `app/services/parsing/languages.py` (new) — `detect_language()` (extension
  → canonical language name: Python, JavaScript, TypeScript, TSX) and
  `get_language_spec()` (lazy-loaded, cached `tree_sitter.Language` +
  `Query` per language, one function per language so adding a new one is
  self-contained)
- `app/services/parsing/tree_sitter_parser.py` (new) — `TreeSitterParser`:
  - Walks a workspace directory, skipping `.git`/`node_modules`/
    `__pycache__`/`.venv`/`dist`/`build`/`.next`/etc, hidden files, and
    anything >1MB
  - Binary detection via NUL-byte sniffing on the first 8KB
  - Parses supported files with tree-sitter, runs a per-language query to
    capture function/class/method/interface definitions
  - De-duplicates nested matches (keeps only outermost definitions, so a
    captured class's methods aren't indexed twice)
  - Files with unsupported languages, or supported languages with zero
    captured units, still produce a `ParsedFile` (empty `units`) so nothing
    is silently dropped — the chunker's fallback picks them up
- `app/services/parsing/chunker.py` (new) — `CodeChunker`:
  - One chunk per extracted `CodeUnit`, preserving function/class
    boundaries, unless a unit exceeds `MAX_CHUNK_CHARS` (4000), in which
    case it's split into line-window sub-chunks (`chunk_type` suffixed
    `_part`)
  - Fixed 60-line window fallback (further split by character budget for
    pathological single long lines) for files with no extracted units
  - Every `CodeChunk` carries `file_path`, `language`, `chunk_type`,
    `chunk_index` (0-based, per file), `start_line`, `end_line`
- `app/services/embedding_service.py` (new) — `EmbeddingService`:
  - Wraps `sentence-transformers`, lazily loads `BAAI/bge-small-en-v1.5`
    once per process behind a thread-safe module-level singleton (not
    reloaded per repository)
  - `embed_chunks(chunks) -> list[EmbeddedChunk]`, batched (`batch_size=32`),
    normalized embeddings; logs a warning if the produced vector dimension
    doesn't match `settings.EMBEDDING_DIMENSION`
- `app/services/qdrant_service.py` (new) — `QdrantService`:
  - `_ensure_collection`: creates `repository.qdrant_collection_name` if it
    doesn't already exist (`settings.EMBEDDING_DIMENSION`-dim, cosine
    distance)
  - `index_chunks`: upserts all embedded chunks in batches of 128, with
    payload `repository_id`/`file_path`/`language`/`chunk_type`/
    `chunk_index`/`start_line`/`end_line`/`text`
- `app/services/repository_indexer.py` — all four pipeline steps
  (`_parse_with_tree_sitter`, `_chunk_code`, `_generate_embeddings`,
  `_index_in_qdrant`) now delegate to the services above instead of raising
  `NotImplementedError`. Added `_update_metadata`, called after a
  successful `_index_in_qdrant`, which populates the previously-unused
  `RepositoryMetadata` model (`total_files`, `total_chunks`,
  `total_size_bytes`, `primary_language`, `languages_breakdown` as JSON).
  The `except NotImplementedError` branch in `index()` is now defensive
  only (kept so a future regression fails cleanly instead of crashing the
  background task).
- `app/services/repository_service.py` — updated two stale comments
  (`# expected: tree-sitter parsing isn't implemented yet` →
  `# defensive only`) now that the pipeline is real; no logic changes.
- `requirements.txt` — replaced `tree-sitter-languages==1.10.2` with
  `tree-sitter-python==0.23.6`, `tree-sitter-javascript==0.23.1`,
  `tree-sitter-typescript==0.23.2`. `tree-sitter-languages` 1.10.2 pins
  `tree-sitter<0.22`, which is incompatible with the project's already-pinned
  `tree-sitter==0.23.2` (different C ABI) — this would have failed at
  import time had it been left in place. Per-language wheels avoid the
  conflict and match how new languages get added going forward.

### Verified
- `pip install`-ed `tree-sitter`, the three per-language grammar wheels,
  `qdrant-client`, `pydantic`/`pydantic-settings`, `sqlalchemy`,
  `psycopg[binary]`, `fastapi`, and other lightweight deps directly in this
  sandbox (PyPI was reachable this session, unlike prior sessions).
- **Live runtime test** of `TreeSitterParser` + `CodeChunker` against a
  hand-built synthetic workspace (Python file with a function + class,
  TypeScript file with a function + class + interface, a Markdown file, and
  a `node_modules/junk.js` file): `node_modules` was correctly never
  walked into; the Python/TypeScript files produced exactly the expected
  `CodeUnit`s (correct type, name, start/end line); the Markdown file fell
  back to fixed-window chunking rather than being dropped. Full output
  captured in this session's transcript.
- Verified `Query(language, query_string).captures(node)` returns
  `{capture_name: [Node, ...]}` for this exact dependency combination
  (`tree-sitter==0.23.2` + the three pinned per-language wheels) before
  relying on that shape in `tree_sitter_parser.py`.
- Verified `qdrant-client==1.12.1`'s `QdrantClient` has
  `collection_exists`/`create_collection`/`upsert`, and
  `qdrant_client.http.models` has `VectorParams`/`Distance`/`PointStruct`
  — `QdrantService()` constructs without error and without making a network
  call at construction time.
- `RepositoryIndexer(db)` constructs successfully with all four real
  sub-services wired in.
- Exercised the full backend import chain in this sandbox's venv:
  `app.services.repository_indexer`, `app.services.repository_service`,
  `app.api.routes.repositories`, and `app.main` (the FastAPI `app` object)
  all import cleanly.
- `python3 -m py_compile` and `ast.parse` across every backend `.py` file —
  0 errors.
- **NOT verified**: `sentence-transformers`/`torch` were not installed in
  this session (multi-GB wheel set, sandbox ran low on disk space), so
  `EmbeddingService.embed_chunks` was never called against a real model.
  No live Qdrant Cloud cluster or live Neon Postgres was available either,
  so `QdrantService.index_chunks` and `RepositoryIndexer._update_metadata`
  were verified structurally (correct API usage) but not against real
  infrastructure. **A full `pending → ... → ready` run has not been
  performed.** See `NEXT_TASK.md` for the exact live-verification steps.

### Milestone Status
- **Milestone 3 (AI indexing pipeline): Implemented.** Tree-sitter parsing
  and chunking verified live in this sandbox; embeddings, Qdrant, and
  Postgres metadata writes verified structurally only, pending your live
  run with real infrastructure. Next up: your verification, then Milestone
  4 (chat/question-answering endpoint) — see `NEXT_TASK.md`.

## Session 4 — 2026-07-02

### Added — Milestone 2, Steps 2-6: ZIP Extraction + Repository API
- `ZipExtractor.prepare_workspace` — fully implemented:
  - Rejects anything that isn't a real ZIP (`zipfile.is_zipfile`), separate
    from the extension check already done by `RepositoryValidator`
  - Zip-slip guard: rejects absolute paths and any `..` path component up
    front, then re-verifies every resolved extraction target stays inside
    the workspace root before writing
  - Zip-bomb guard: rejects archives whose uncompressed contents exceed 1GB
    or whose overall compression ratio exceeds 100:1
  - Skips `.git`, `node_modules`, `__pycache__`, `.venv`, `dist`, `build`,
    and similar VCS/dependency/build directories during extraction (not
    after — never writes them to disk)
  - Unwraps a single top-level directory (e.g. `repo-main/`) so the
    workspace root is the repo root, matching what GitHub import produces
  - Extracts by reading each member's bytes directly (`archive.open()` +
    manual copy), not `extractall()`, so symlink targets are written as
    inert file content rather than being materialized as filesystem links
- `ZipExtractor.cleanup` — removes the whole `codeatlas_zip_*` temp root
  (walks up from the possibly-unwrapped workspace path to find it)
- `app/schemas/repository.py` (new) — `RepositoryImportRequest`,
  `RepositoryResponse`, `RepositoryListResponse`
- `app/services/repository_service.py` (new) — application layer:
  - `create_from_github_url` / `create_from_zip_upload` — validate, create a
    `Repository` row (`status=PENDING`), schedule indexing via
    `BackgroundTasks`
  - `list_repositories` / `get_repository` / `delete_repository` —
    owner-scoped reads/writes
  - Background-task entry points (`_run_github_indexing`,
    `_run_zip_indexing`) open their own `SessionLocal()` since the
    request's session is gone by the time a background job runs
  - ZIP uploads are staged to `settings.UPLOAD_STORAGE_DIR` before
    scheduling (the `UploadFile` stream doesn't survive past the request),
    then deleted once the background job finishes either way
- `app/api/routes/repositories.py` (new) — `POST /upload`, `POST /import`,
  `GET /`, `GET /{id}`, `DELETE /{id}`, all behind `get_current_user`,
  registered in `main.py` under `/api/v1`
- `app/core/config.py` — added `UPLOAD_STORAGE_DIR` setting

### Verified
- `python3 -m py_compile` + `ast.parse` across every backend `.py` file —
  0 errors
- Standalone reproduction of the ZIP extraction guard logic (zip-slip +
  skip-dir filtering), run against hand-built test archives: correctly
  extracted a nested repo while dropping its `.git/` dir, and correctly
  blocked a `../../etc/evil.txt` path-traversal attempt
- Manual trace of the route → service → indexer → background-task call
  chain for all 5 new routes, and of the model field mapping in both
  `create_from_*` functions against `app/models/repository.py`
- **NOT verified live**: this sandbox has no network access, so
  `pip install`, running `uvicorn`, and exercising `/docs` (Swagger)
  end-to-end was not possible. See `NEXT_TASK.md` for the exact steps to
  run before trusting this fully - in particular, confirm the expected
  `PENDING → EXTRACTING → PARSING → FAILED` progression (FAILED is
  expected until Tree-sitter lands) for both ZIP and GitHub imports.

### Milestone Status
- **Milestone 2, Steps 1-6 (ingestion pipeline + API): Complete**, pending
  your live Swagger verification. Next up: **Tree-sitter parsing** (Step 7),
  intentionally deferred until now so it has a working import pipeline to
  run against.

## Session 3 — 2026-07-01

### Added — Milestone 2, Step 1: GitHub Repository Import
- `RepositoryValidator.validate_zip_upload` — implemented: extension check
  against `settings.ALLOWED_UPLOAD_EXTENSIONS`, empty-file rejection, size
  check against `settings.MAX_UPLOAD_SIZE_MB`
- `RepositoryValidator.check_github_reachable(owner, repo)` — new method,
  calls the unauthenticated GitHub REST API (`GET /repos/{owner}/{repo}`)
  before any clone is attempted:
  - `404` → repo not found *or* private (GitHub doesn't distinguish for
    unauthenticated callers — which is exactly the "public repos only"
    behavior this milestone wants)
  - `403` → likely GitHub's unauthenticated rate limit (60 req/hr/IP)
  - `200` with `"private": true` → explicitly rejected
  - Network/timeout failures surfaced as clean, user-safe errors
- `GitHubImportService.prepare_workspace` — fully implemented:
  1. Validates URL shape (`RepositoryValidator.validate_github_url`) and
     reachability (`check_github_reachable`)
  2. Shallow clones (`git clone --depth=1 --single-branch`) via
     `subprocess.run` into a fresh `tempfile.mkdtemp()` directory, with a
     120s timeout
  3. Strips the cloned `.git` directory afterward — the pipeline only needs
     a source-file snapshot, not history
  4. Every failure path (invalid URL, private/missing repo, clone timeout,
     git not runnable, non-zero git exit) is converted to
     `RepositorySourceError` with a clear, user-safe message
- `GitHubImportService.cleanup` — implemented:
  `shutil.rmtree(workspace_path, ignore_errors=True)`
- `requirements.txt` — added `httpx==0.28.1` (used for the GitHub
  reachability check)

### Verified
- `python3 -m py_compile` on all modified files — 0 syntax errors
- `ast.parse` re-check on both modified service files — 0 errors
- Runtime import/dependency install could not be verified in this sandbox
  (no network access to PyPI or GitHub); logic was verified by inspection
  and mirrors the existing exception-handling conventions used elsewhere
  in the codebase (`RepositorySourceError`/`RepositoryValidationError` with
  `message` + `status_code`)

### Milestone Status
- **Milestone 2, Step 1 (GitHub import): Complete.** Next up per
  `NEXT_TASK.md`: `ZipExtractor.prepare_workspace` (Step 2).

## Session 2 — 2026-07-02

### Fixed
- **Bug:** Registration failed with `psycopg.errors.UndefinedTable: relation
  "users" does not exist`. Root cause: Alembic was configured but no
  migration had ever been generated (`alembic/versions/` only had `.gitkeep`).
- **Fix:** Added the initial Alembic migration
  (`674e55594d66_create_users_repositories_repository_.py`), hand-authored
  and cross-checked column-by-column against the SQLAlchemy models via AST
  inspection. Creates `users`, `repositories`, `repository_metadata`, the
  `repository_status` and `repository_source_type` enums, all indexes,
  foreign keys (both `ON DELETE CASCADE`), and constraints.

### Added — Architecture: Dual Repository Sources (Milestone 2 kickoff)
- `Repository` model: added `source_type` (`zip_upload` | `github_url`) and
  `source_url` (nullable); `original_filename` changed to nullable (ZIP-only)
- `app/services/repository_sources/base.py` — `RepositorySource` ABC (shared
  contract for materializing a repo reference into a local workspace),
  `WorkspaceResult`, `RepositorySourceError`
- `app/services/repository_sources/zip_extractor.py` — `ZipExtractor` skeleton
- `app/services/repository_sources/github_import_service.py` —
  `GitHubImportService` skeleton
- `app/services/repository_validator.py` — `RepositoryValidator`
  (GitHub URL shape validation implemented; size/reachability checks stubbed)
- `app/services/repository_indexer.py` — `RepositoryIndexer`, the single
  shared pipeline both ZIP upload and GitHub import feed into (status
  transitions, cleanup guarantee, pipeline step stubs)

### Verified
- All new/modified backend files pass `python3 -m py_compile`
- Migration columns cross-checked 1:1 against model definitions via AST parsing
- Runtime import test: all new services import and instantiate correctly;
  `RepositoryValidator.resolve_source_type` and `.validate_github_url`
  exercised directly and behave as expected

### Milestone Status
- **Milestone 1 (Foundation & Auth): Verified & Completed**
- **Milestone 2 (Repository Import & Indexing): Architecture in progress** —
  interfaces defined, implementation not started (by design, per instructions)

## Session 1 — 2026-07-01

### Added
- Initial monorepo scaffold (`/backend`, `/frontend`)
- **Backend**
  - Pydantic Settings-based config (`app/core/config.py`) covering DB, JWT,
    Qdrant, Groq, embeddings, and upload limits
  - SQLAlchemy engine/session setup for Neon PostgreSQL (`app/db/session.py`)
  - ORM models: `User`, `Repository`, `RepositoryMetadata` (with
    `RepositoryStatus` enum for ingestion pipeline tracking)
  - JWT auth utilities: bcrypt password hashing, token create/decode
    (`app/core/security.py`)
  - Auth schemas (register/login/token/user) via Pydantic
  - `auth_service.py` — register/login business logic with `AuthError`
  - `get_current_user` FastAPI dependency (Bearer token auth)
  - Auth routes: `POST /auth/register`, `POST /auth/login`, `GET /auth/me`
  - FastAPI app entry point with CORS, global exception handler, `/health`
  - Alembic migration setup (config wired to app settings + models)
  - `requirements.txt` and `.env.example`
- **Frontend**
  - Vite + React 18 + TypeScript + Tailwind + shadcn/ui theme setup
  - Typed API client with JWT attachment and error parsing
  - `AuthProvider` / `useAuth()` React context for global auth state
  - shadcn primitives: Button, Input, Label
  - Login, Register, and placeholder Dashboard pages
  - `ProtectedRoute` wrapper redirecting unauthenticated users
  - Full routing wired in `App.tsx`
  - `.env.example` for API base URL
- Root `.gitignore`, `ARCHITECTURE.md`, `PROJECT_PROGRESS.md`, `NEXT_TASK.md`

### Configuration Notes
- Default Groq model set to `qwen/qwen3.6-27b` (replaces deprecated
  `qwen/qwen3-32b`, which shuts down 2026-07-17)
- No Docker used anywhere in the stack
- Chat history / conversation history / LLM responses are explicitly **not**
  persisted to the database, per project constraints

### Verified
- `npm install` + `npx tsc -b` in `/frontend` — 0 type errors
- `python3 -m py_compile` across all backend source files — 0 syntax errors

### Stopped At
End of auth foundation (backend + frontend). RAG ingestion pipeline
(upload, tree-sitter parsing, embeddings, Qdrant storage) not yet started —
see `NEXT_TASK.md`.

---

## Milestone 5 — Frontend Foundation & Repository Dashboard (Session 8)

### Added
- `frontend/src/api/` — `client.ts` (Axios instance, JWT interceptor,
  `ApiError`), `auth.ts`, `repositories.ts`, `chat.ts`
- `frontend/src/types/repository.ts`, `types/chat.ts` — mirrors of backend
  Pydantic schemas
- `frontend/src/hooks/use-repositories.ts`, `use-repository.ts` — TanStack
  Query hooks with status-aware polling
- `frontend/src/hooks/use-chat.ts` — local chat conversation state
- `frontend/src/components/layout/` — `Sidebar`, `AppShell`
- `frontend/src/components/repository/` — `RepoCard`, `RepoGrid`,
  `StatusBadge`, `ImportRepositoryModal`, `RepoCardSkeleton`, `EmptyRepositoriesState`
- `frontend/src/components/progress/progress-stages.tsx` — animated pipeline
  checklist + progress bar
- `frontend/src/components/chat/` — `ChatMessageBubble`, `SourceCard`,
  `ChatInput`, `ChatWelcome`, `RepoInfoPanel`
- `frontend/src/components/ui/` — `dialog.tsx`, `badge.tsx`, `skeleton.tsx`, `textarea.tsx`
- `frontend/src/pages/dashboard-page.tsx` (rewritten), `pages/chat-page.tsx` (new)
- `frontend/src/utils/status.ts` — status label/color/pipeline mapping shared
  by the dashboard and chat progress UI

### Changed
- `frontend/src/hooks/use-auth.tsx` rewritten on top of the new Axios API
  layer (same public interface — no changes needed in consumers)
- `frontend/src/App.tsx` — added `QueryClientProvider`, `/chat/:repositoryId` route
- `frontend/src/pages/login-page.tsx`, `register-page.tsx`,
  `components/auth-card.tsx` — restyled dark glass card with Framer Motion
  entrance animation and loading spinners; same validation/logic as before
- `frontend/index.html` — `<html class="dark">` (dark mode by default),
  page title updated to "CodeAtlas"
- `frontend/tailwind.config.js` — added `@tailwindcss/typography` plugin
- `frontend/package.json` — added `@tanstack/react-query`, `axios`,
  `framer-motion`, `react-markdown`, `remark-gfm`, `react-syntax-highlighter`
  (+ `@types/react-syntax-highlighter`), `@radix-ui/react-dialog`,
  `@tailwindcss/typography`

### Removed
- `frontend/src/lib/api-client.ts`, `frontend/src/lib/auth-api.ts` — superseded
  by `src/api/*` (fetch-based calls replaced with the Axios layer used
  throughout the rest of Milestone 5)

### Design Notes
- No backend files were modified. No new endpoints, env vars (beyond the
  pre-existing `VITE_API_BASE_URL`), or invented API behavior.
- The progress UI intentionally reflects only the real 5-value
  `RepositoryStatus` enum (`pending/extracting/parsing/embedding/ready`,
  plus `failed`) rather than the spec mock's more granular illustrative
  steps — see `ARCHITECTURE.md §8`.
- Chat has no server-persisted history, matching the backend's stateless
  chat endpoint; the conversation lives in local component state only.

### Verified
- Manual review of every `@/`-aliased import across the new/changed source
  tree against the actual file paths (no npm registry access in this
  environment to run `tsc -b` directly — see `NEXT_TASK.md` for the
  install + type-check step to run locally).

### Stopped At
Frontend dashboard + chat UI implemented against the existing backend API
surface. File tree / Monaco file viewer, ZIP-upload UI, and a Settings page
are deferred — see `NEXT_TASK.md`.
