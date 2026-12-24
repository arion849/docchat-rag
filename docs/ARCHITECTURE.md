# DocChat — Architecture & Design Notes

This document explains *why* the system is shaped the way it is. It is meant
to be read alongside the code stubs in `backend/app/`.

## 1. Goals

- **Verifiable answers.** Every answer ships with the source chunks that
  produced it, so users can check the model rather than trust it blindly.
- **Zero embedding cost.** Embeddings run locally via ChromaDB's built-in
  ONNX function (all-MiniLM-L6-v2 on `onnxruntime`); only the final generation
  step calls an external LLM.
- **Provider independence.** The LLM is hidden behind a small interface so the
  default (Groq, free) can be swapped for Claude or GPT-4o with one env var.
- **Clean, legible structure.** Routers, services, models, and the LLM layer
  are separated so the codebase reads like a production service.

## 2. Request flows

### Ingestion (`POST /documents/upload`)

```
file ──▶ validate type/size ──▶ extract_text ──▶ chunk_text
     ──▶ embed_texts ──▶ vector_store.add_chunks ──▶ {document_id, num_chunks}
```

- **Extraction** (`services/chunking.py`): `pypdf` for PDFs, `python-docx`
  for DOCX (paragraphs and tables, in document order), direct decode for TXT, then whitespace normalization.
- **Chunking**: fixed-size character windows (`CHUNK_SIZE`) with overlap
  (`CHUNK_OVERLAP`) so context isn't severed at boundaries. Both ends are
  boundary-aware: window ends prefer a paragraph break, then a sentence end;
  overlap starts snap forward to the next sentence start. Since chunks are
  shown verbatim in the verification panel, they have to read cleanly.
- **Embedding** (`services/embeddings.py`): `all-MiniLM-L6-v2` via chromadb's
  bundled ONNX function (no torch dependency); the ~80MB model downloads on
  first use and is cached, the function instance is created once and reused.
- **Persistence** (`services/vector_store.py`): each chunk stored in ChromaDB
  with metadata `{document_id, owner, chunk_index, filename, ingested_at, ...}`; ids are
  `f"{document_id}:{i}"`.

### Document management (`GET /documents`, `DELETE /documents/{id}`)

Listing aggregates chunk metadata into one entry per document (newest
first) — fine at demo scale, where a handful of documents live in the
store. Deletion removes all of a document's chunk ids. The frontend
surfaces both as a "shelf" on the landing card, so a returning visitor can
reopen or clean up earlier uploads.

### Privacy (`app/session.py`)

The public demo has no accounts, but visitors must not see each other's files.
Each browser generates a 192-bit random session ID, keeps it in
`localStorage`, and sends it as `X-Session-Id`. The backend stores only its
SHA-256 hash, as `owner` on every chunk. Every read in `vector_store.py` goes
through one filter (`_visible_to`): the caller's own unexpired documents plus
the public sample. Someone else's document ID behaves exactly like one that
doesn't exist (404).

Uploads are hidden after `DOCUMENT_TTL_HOURS` (24) and deleted by an hourly
sweep. The trade-off is that the ID is a bearer secret in browser storage:
clearing it loses access to the uploads, and there is no way to share a shelf
between devices. That suits a demo; a real product would add accounts.
`tests/test_sessions.py` checks isolation against a real Chroma store, because
the guarantee lives in the filters a mock would skip.

### Summaries

Similarity search is a poor fit for "summarize this", so summary mode reads
passages in document order. Documents over `SUMMARY_CONTEXT_CHARS` are sampled
evenly from start to end, and the UI says how many passages were used.

### Query (`POST /query`, `POST /query/stream`)

```
question ──▶ embed ──▶ vector_store.query_chunks(top_k, document_id?)
         ──▶ build grounded prompt ──▶ LLM.complete ──▶ {answer, sources, model}
```

- `/query` returns the whole answer in one JSON response; `/query/stream`
  delivers the same pipeline over **Server-Sent Events** — a `sources` event
  first (so the verification panel renders before generation starts), then
  `delta` events with answer text, then `done`. Failures after streaming
  has begun arrive as an `error` event, since the 200 status is already sent.

- Retrieval can be scoped to one `document_id` (via a Chroma `where` filter) or
  search across everything on the visitor's shelf.
- The prompt (`services/rag.py`) separates `CONTEXT` from the `QUESTION` and
  instructs the model to answer only from context and to say "I don't know"
  when the answer isn't present — reducing hallucination.
- **Follow-up questions**: the request may carry recent `history` turns,
  rendered as a bounded `CONVERSATION SO FAR` section (last 4 turns, long
  answers truncated). Retrieval still embeds the raw question only — a
  deliberate simplification; query condensation via the LLM would cost an
  extra call per question.
- **Cross-document questions**: `document_id` is optional — without it,
  retrieval searches every document the visitor can see. In that case each context
  block is labeled with its filename (`[Source 1] (from lease.pdf)`) so the
  model can say where a fact came from, and the response's `SourceChunk`s
  carry `filename` so the UI can label each passage. The frontend exposes
  this as "Ask across all documents" on the landing shelf; the verification
  panel then trades the document spine (which is single-document geography)
  for per-passage document labels.

### Answer-span highlighting (`services/highlighting.py`)

Once an answer is complete, the backend marks which sentences inside each
cited passage actually back it, and the verification panel highlights them —
the user reads two highlighted lines instead of re-scanning an 800-character
chunk. The response's `highlights` field (and the SSE `done` event) carries
`(start, end)` character spans per source, parallel to `sources`.

Matching is purely lexical, by design: grounded answers reuse the document's
own wording, so content-word overlap between answer sentences and passage
sentences separates support from topic-adjacency well. For each answer
sentence (scoped to the sources its `[Source N]` markers name; unmarked
sentences are checked against all cited sources), a passage sentence is
highlighted when the weighted overlap covers ≥ 60% of either side's content
words — answer-side coverage catches restatement, passage-side coverage
catches a long answer sentence that absorbed a short passage line. Numbers
weigh double (a matching "$75" is strong evidence), inflection drift is
tolerated via shared stems ("incurs"/"incurred"), and adjacent spans merge.
An LLM-based "quote your evidence" pass would handle paraphrase better, but
costs a second call per question and can hallucinate quotes; the lexical
approach is free, deterministic, and unit-testable.

## 3. The LLM abstraction

`app/llm/` is the only place that knows about provider SDKs.

```
base.py          # LLMProvider Protocol: .model + .complete / .complete_stream
groq_provider.py
anthropic_provider.py
openai_provider.py
factory.py       # get_llm() -> provider selected by settings.llm_provider
```

`services/rag.py` calls `get_llm()` and never imports a provider directly.
Adding a provider = implement the Protocol + register it in `factory.py`.

## 4. Configuration

`app/config.py` uses `pydantic-settings`. Every tunable — provider, model
names, chunk sizes, `top_k`, persistence path, CORS — is an environment
variable with a sane default. Secrets are read from the environment only and
never hardcoded.

## 5. Key decisions & trade-offs

| Decision | Why | Trade-off |
|---|---|---|
| Local ONNX embeddings (MiniLM via chromadb) | Free, fast, CPU-only — no torch (~450MB lighter install) | Lower ceiling than hosted embedding models; fixed to one model |
| ChromaDB persistent local | Zero infra, easy demo | Single-node; not for large-scale multi-tenant use |
| Character chunking + overlap, sentence-aligned at both ends | Simple, predictable, passages display cleanly | Less semantically aware than recursive/token splitting |
| Groq `openai/gpt-oss-120b` default, low reasoning effort | Free tier; Groq's suggested replacement for the retired Llama 3.3 70B | Rate-limited on free tier |
| Embedding batches of 4 | ~280MB peak instead of ~750MB (200-chunk benchmark), same speed | None measured on CPU |
| Anonymous sessions instead of accounts | Private uploads with no sign-up | No cross-device access |
| Monorepo (backend + frontend) | Simplest to run/portfolio | Two deploy roots if hosted later |

## 6. Possible extensions

- Token-aware / recursive chunking
- Re-ranking retrieved chunks before generation
- Accounts, for documents that outlive a browser session
- Embedding-based highlight matching (handles paraphrase the lexical
  alignment misses)

## 7. Deployment

Hosted as a public demo on **Railway** (backend) + **Vercel** (frontend),
deployed straight from the GitHub repo.

- **Backend → Railway** (Hobby plan): Dockerfile build with root directory
  `backend/`; `railway.json` pins the builder and the `/health` healthcheck.
  The ~80MB ONNX embedding model is baked into the image at build time so a
  fresh deploy never stalls on a first-request download. A volume mounted at
  `/data` (`CHROMA_PERSIST_DIR=/data/chroma`) keeps ingested documents across
  restarts. The rate limiter reads the visitor IP from `X-Real-IP`, which
  Railway's edge sets; `X-Forwarded-For` can be forged by the client.
- **Frontend → Vercel** (free): root directory `frontend/`;
  `NEXT_PUBLIC_API_BASE_URL` points at the Railway domain, which lists the
  Vercel URL in `CORS_ORIGINS`.

### Demo hardening

- **Rate limiting** (`app/rate_limit.py`, slowapi): per-IP limits on `/query`
  and `/documents/*` (defaults `10/minute` and `5/minute`) protect the shared
  Groq key. In-memory storage is
  deliberate: single process, demo-grade; Groq's own quota is the hard
  backstop. `/health` is unlimited so healthchecks never 429.
- **Sample document** (`app/services/sample_doc.py`): a fictional lease ships
  in the image and is ingested lazily on the first "Try a sample lease" click,
  idempotently under the stable id `sample` — so the demo works in one click
  even on a fresh volume.
