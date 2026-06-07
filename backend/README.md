# DocChat — Backend

FastAPI service for the DocChat RAG system. See the
[root README](../README.md) for the full architecture and overview.

## Quickstart

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then add your GROQ_API_KEY
uvicorn app.main:app --reload --port 8000
```

API docs are served at http://localhost:8000/docs once running.

## Tests

```bash
pytest
```

## Structure

```
app/
  main.py        # app factory, CORS, router wiring, /health
  config.py      # all settings via env vars (LLM switch lives here)
  routers/       # HTTP endpoints (documents, query)
  services/      # chunking, embeddings, vector_store, rag orchestration
  llm/           # provider abstraction (base + groq/anthropic/openai + factory)
  models/        # pydantic request/response schemas
tests/           # pytest suite (TestClient based)
```
