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

- **Extraction** (`services/chunking.py`): `pypdf` for PDFs, direct decode for
  TXT, then whitespace normalization.
- **Chunking**: fixed-size character windows (`CHUNK_SIZE`) with overlap
  (`CHUNK_OVERLAP`) so context isn't severed at boundaries.
- **Embedding** (`services/embeddings.py`): `all-MiniLM-L6-v2` via chromadb's
  bundled ONNX function (no torch dependency); the ~80MB model downloads on
  first use and is cached, the function instance is created once and reused.
- **Persistence** (`services/vector_store.py`): each chunk stored in ChromaDB
  with metadata `{document_id, chunk_index}`; ids are `f"{document_id}:{i}"`.

### Query (`POST /query`)

```
question ──▶ embed ──▶ vector_store.query_chunks(top_k, document_id?)
         ──▶ build grounded prompt ──▶ LLM.complete ──▶ {answer, sources, model}
```

- Retrieval can be scoped to one `document_id` (via a Chroma `where` filter) or
  search across everything ingested.
- The prompt (`services/rag.py`) separates `CONTEXT` from the `QUESTION` and
  instructs the model to answer only from context and to say "I don't know"
  when the answer isn't present — reducing hallucination.

## 3. The LLM abstraction

`app/llm/` is the only place that knows about provider SDKs.

```
base.py          # LLMProvider Protocol: .model + .complete(system, user)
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
| Character chunking + overlap | Simple, predictable | Less semantically aware than recursive/token splitting |
| Groq `llama-3.3-70b-versatile` default | Free tier, strong quality | Rate-limited on free tier |
| Monorepo (backend + frontend) | Simplest to run/portfolio | Two deploy roots if hosted later |

## 6. Possible extensions

- Token-aware / recursive chunking
- Multi-document management UI and per-document deletion
- Streaming answers (SSE) to the frontend
- Re-ranking retrieved chunks before generation
- Auth + per-user collections for a multi-tenant version

## 7. Deployment notes (optional)

Runs entirely locally for the portfolio demo. If hosted later:

- **Backend → Railway**: deploy the `backend/` directory; set env vars in the
  Railway dashboard; ensure the Chroma persist dir is on a mounted volume.
- **Frontend → Vercel**: deploy the `frontend/` directory; set
  `NEXT_PUBLIC_API_BASE_URL` to the Railway backend URL.

No restructuring is needed to move from local to hosted.
