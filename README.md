# DocChat

> Upload a document, ask it questions in plain English, and get answers grounded in the source — with the exact passages used shown for verification.

DocChat is an AI-powered **Retrieval-Augmented Generation (RAG)** system. You upload a PDF or TXT file; it is chunked, embedded, and stored in a local vector database. When you ask a question, the most relevant chunks are retrieved and passed to an LLM with a grounded prompt. The answer is returned alongside the top source chunks so you can confirm it.

## Demo

<!-- TODO: replace with a real recording -->
![DocChat demo](docs/demo.gif)

*(Placeholder — drop a `demo.gif` into `docs/` once the app is running.)*

## Features

- Upload **PDF or TXT** documents
- Automatic **chunking + local embedding** on upload (no embedding API cost)
- Natural-language **query endpoint** with relevant-chunk retrieval
- Answers returned with the **top 3 source chunks** for verification
- **Pluggable LLM**: defaults to Groq (free tier); switch to Claude or GPT-4o with one config change
- Clean **FastAPI** backend (routers / services / models) and a minimal **Next.js + Tailwind** frontend
- **Pytest** suite and **GitHub Actions** CI
- No hardcoded secrets — everything via environment variables

## Architecture

```mermaid
flowchart TD
    subgraph Client["Frontend — Next.js + Tailwind"]
        U[Upload area]
        C[Chat interface]
        S[Source display]
    end

    subgraph API["Backend — FastAPI"]
        DR["/documents/upload"]
        QR["/query"]
    end

    subgraph Pipeline["Services"]
        CH[Chunking<br/>pypdf + splitter]
        EM[Embeddings<br/>sentence-transformers]
        VS[(ChromaDB<br/>persistent vector store)]
        RAG[RAG orchestrator]
    end

    subgraph LLMs["LLM abstraction (1 config switch)"]
        GR[Groq<br/>llama-3.3-70b-versatile]
        AN[Anthropic<br/>Claude]
        OA[OpenAI<br/>GPT-4o]
    end

    U -->|PDF/TXT| DR
    DR --> CH --> EM --> VS

    C -->|question| QR
    QR --> RAG
    RAG -->|embed question| EM
    RAG -->|retrieve top-k| VS
    RAG -->|grounded prompt| GR
    RAG -.swap.-> AN
    RAG -.swap.-> OA
    GR -->|answer| QR
    QR -->|answer + sources| C
    QR --> S
```

**Ingestion:** `upload → extract text → chunk → embed → persist to Chroma`
**Query:** `question → embed → retrieve top-k chunks → grounded prompt → LLM → answer + sources`

## Project structure

```
DocChat/
├── backend/                 # FastAPI service
│   ├── app/
│   │   ├── main.py          # app factory, CORS, router wiring, /health
│   │   ├── config.py        # all settings via env vars (LLM switch lives here)
│   │   ├── routers/         # documents.py, query.py
│   │   ├── services/        # chunking, embeddings, vector_store, rag
│   │   ├── llm/             # base + groq/anthropic/openai providers + factory
│   │   └── models/          # pydantic request/response schemas
│   ├── tests/               # pytest suite (TestClient based)
│   ├── requirements.txt     # pinned dependencies
│   └── .env.example
├── frontend/                # Next.js + Tailwind UI
│   ├── app/                 # layout, page
│   ├── components/          # UploadArea, ChatInterface, MessageBubble, SourceList
│   ├── lib/api.ts           # typed backend client
│   └── .env.local.example
├── docs/
│   └── ARCHITECTURE.md      # deeper design notes & decisions
└── .github/workflows/ci.yml # runs backend tests on push/PR
```

## Setup

### Prerequisites

- Python 3.12+
- Node.js 18+
- A free [Groq API key](https://console.groq.com) (or Anthropic/OpenAI key if you switch providers)

### 1. Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then add your GROQ_API_KEY
uvicorn app.main:app --reload --port 8000
```

Interactive API docs: http://localhost:8000/docs

### 2. Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local   # defaults to http://localhost:8000
npm run dev
```

App: http://localhost:3000

### 3. Tests

```bash
cd backend
pytest
```

## Switching the LLM

The provider is a single environment variable. In `backend/.env`:

```bash
LLM_PROVIDER=groq        # default — free
# LLM_PROVIDER=anthropic # then set ANTHROPIC_API_KEY
# LLM_PROVIDER=openai    # then set OPENAI_API_KEY
```

No code changes required — `app/llm/factory.py` resolves the right provider at runtime.

## Configuration

All settings are environment variables, documented in `backend/.env.example`. Nothing is hardcoded; secrets are never committed (`.env` is gitignored).

## Status

Scaffold complete — folder structure, documented stubs, config, docs, and CI are in place. Implementation of the ingestion/query logic is the next step (see the `TODO` markers throughout `backend/app/`).

## License

MIT (add a `LICENSE` file before publishing).
