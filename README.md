# DocChat

> Upload a document, ask it questions in plain English, and get answers grounded in the source — with the exact passages used shown for verification.

DocChat is an AI-powered **Retrieval-Augmented Generation (RAG)** system. You upload a PDF, DOCX, or TXT file; it is chunked, embedded, and stored in a local vector database. When you ask a question, the most relevant chunks are retrieved and passed to an LLM with a grounded prompt. The answer is returned alongside the top source chunks so you can confirm it.

## Live demo

- **App:** [doc-chat-msyj.vercel.app](https://doc-chat-msyj.vercel.app)
- **API docs (OpenAPI):** [docchat-production-d194.up.railway.app/docs](https://docchat-production-d194.up.railway.app/docs)

No document handy? Click **"Try a sample lease"** on the landing card and ask
things like *"Can I have a dog?"* or *"What happens if I break the lease early?"*

> The demo runs on a small hosted instance with per-IP rate limits
> (10 questions/min, 5 uploads/min) to keep the free LLM quota healthy.

![DocChat demo](docs/demo.gif)

*Sample lease → streamed answer with a clickable inline citation and the
supporting lines highlighted in the passage → one-click summary → a second
document uploaded → one question asked across both documents, each cited
passage labeled with its source file. Still frame:
[docs/screenshot.png](docs/screenshot.png) (recorded with
[scripts/record-demo.mjs](scripts/record-demo.mjs)).*

## Features

- Upload **PDF, DOCX, or TXT** documents (drag & drop)
- Automatic **chunking + local embedding** on upload — ONNX MiniLM via
  ChromaDB, no embedding API cost, no GPU stack
- Natural-language questions answered with a **grounded prompt** — the model
  is instructed to answer only from your document and cite its sources
- **Multi-turn conversation** — follow-ups like *"what about cats?"* work:
  recent turns are sent with each question so the model can resolve them
- **Streaming answers** — sources arrive instantly, then the answer streams
  in token-by-token over Server-Sent Events
- **Verification panel**: every answer shows numbered citation pills — and
  `[Source N]` mentions inside the answer are clickable too; click one to see
  the exact passage, its match strength, and a **document spine** marking
  where it sits in the file
- **Answer-span highlighting** — inside each cited passage, the exact
  sentences the answer drew from are highlighted. Computed server-side by
  lexically aligning answer sentences with passage sentences: deterministic
  and free (no second LLM call)
- **Ask across all documents** — one click switches the chat from a single
  file to your whole shelf; retrieval spans every document on it and each
  cited passage is labeled with the file it came from
- **Pluggable LLM**: defaults to Groq (free tier); switch to Claude or GPT-4o
  with one config change
- Clean **FastAPI** backend (routers / services / models) and a
  **Next.js + Tailwind** frontend
- **One-click sample document** — try the demo without uploading anything
- **Document shelf** — your recent uploads are listed on the landing card;
  reopen one with a click or delete it
- **Private by default, no sign-up** — each browser gets an anonymous session
  and only ever sees its own uploads, which are deleted after about 24 hours
- **Per-IP rate limiting** so the public demo can run safely on a shared LLM key
- **Pytest** suite (offline, mocked providers) and **GitHub Actions** CI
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
        EM[Embeddings<br/>ONNX MiniLM via ChromaDB]
        VS[(ChromaDB<br/>persistent vector store)]
        RAG[RAG orchestrator]
    end

    subgraph LLMs["LLM abstraction (1 config switch)"]
        GR[Groq<br/>gpt-oss-120b]
        AN[Anthropic<br/>Claude]
        OA[OpenAI<br/>GPT-4o]
    end

    U -->|PDF/DOCX/TXT| DR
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
│   │   ├── services/        # chunking, embeddings, vector_store, rag, highlighting
│   │   ├── llm/             # base + groq/anthropic/openai providers + factory
│   │   └── models/          # pydantic request/response schemas
│   ├── tests/               # pytest suite (TestClient based)
│   ├── evals/               # labelled questions + retrieval/answer scoring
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

## Evaluation

[`backend/evals`](backend/evals) holds 46 labelled questions about two
fictional documents (the sample lease and an employee handbook): direct
questions, paraphrases, questions that need two passages, follow-ups, and 10
that the documents don't answer.

**Retrieval** is scored through the app's own search code on every pull
request, and CI fails if it gets worse. A question counts as a hit only when
all the evidence it needs is in the top results. The app sends the top 3 to
the LLM, so Hit@3 is the number that matters most.

| Search scope | Questions | Hit@1 | Hit@3 | Hit@5 | MRR |
|---|---|---|---|---|---|
| One document | 36 | 61% | 81% | 92% | 0.74 |
| All documents | 36 | 56% | 81% | 83% | 0.70 |

| Hit@3 by question type | Direct | Paraphrase | Two passages | Follow-up |
|---|---|---|---|---|
| Both scopes | 13/13 | 10/14 | 4/4 | 2/5 |

What this shows:

- Follow-ups are the weakest spot. Only the latest question is embedded, so
  *"And how much is that?"* is searched without its subject.
- Paraphrases miss when the wording differs: *"Can I paint the walls?"* ranks
  the clause about "alterations" 8th.
- The match score can't tell when to say "I don't know". Unanswerable
  questions score up to 0.56, and answerable ones start at 0.16.

The set is small and hand-written, so one question moves a score by about 3
points. Use it to compare versions, not as a general accuracy claim.

**Answers** come from the real LLM (gpt-oss-120b on Groq, one run, one
document at a time). Scoring is rule-based: expected facts, cited passages and
"I don't know".

| Measure | Result |
|---|---|
| Correct when retrieval found the evidence | 29/29 |
| Cited passages contain the evidence, when it was found | 25/29 |
| Says "I don't know" when the document has no answer | 10/10 |
| Correct overall | 30/36 |

All six wrong answers happened because retrieval missed the passage. Five of
them said "I don't know"; one follow-up (*"Can I keep the ones I don't use?"*)
confidently answered about the wrong topic. One answer counted as correct,
*"How much notice before moving out?"*, gave the right number from a different
clause. The four citation misses were a missing citation, a wrong passage, a
source number that doesn't exist, and one of two passages left uncited. Every
answer is in [`answers.json`](backend/evals/answers.json).

```bash
cd backend
python -m evals.run retrieval                    # no API key needed
python -m evals.run retrieval --update-baseline  # after an intended change
python -m evals.run answers                      # 46 LLM calls, about 10 minutes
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

## Deployment

The demo runs on **Railway** (backend, Dockerfile build) and **Vercel**
(frontend). Both deploy directly from this repo.

### Backend — Railway

1. New Project → Deploy from GitHub repo → set **Root Directory** to `backend`
   (`backend/railway.json` configures the Dockerfile build and `/health` check).
2. Attach a **Volume** mounted at `/data` so uploads survive restarts.
3. Set variables:

   | Variable | Value |
   |---|---|
   | `GROQ_API_KEY` | your key |
   | `CHROMA_PERSIST_DIR` | `/data/chroma` |
   | `CORS_ORIGINS` | `["https://<your-frontend>.vercel.app","http://localhost:3000"]` |
   | `RAILWAY_RUN_UID` | `0` — the volume mount is root-owned; without this the non-root container user cannot write to `/data` ([Railway's documented workaround](https://docs.railway.com/reference/volumes)) |

4. Settings → Networking → Generate Domain, then check `https://<domain>/health`.

The Dockerfile bakes the ~80MB ONNX embedding model into the image at build
time, so the service answers immediately after every deploy. Per-IP rate
limits (`RATE_LIMIT_QUERY`, `RATE_LIMIT_UPLOAD`) protect the shared LLM key.

**Keeping it cheap:** Railway bills mostly for memory. Embedding in small
batches (`EMBEDDING_BATCH_SIZE=4`) cut the peak from about 750MB to 280MB in a
200-chunk benchmark, with no loss of speed. Set a usage limit in Railway's
workspace settings as a hard stop; the LLM runs on Groq's free tier.

### Frontend — Vercel

1. Import the repo → set **Root Directory** to `frontend` (Next.js auto-detected).
2. Set `NEXT_PUBLIC_API_BASE_URL` to the Railway domain.
3. Deploy, then add the Vercel URL to `CORS_ORIGINS` on Railway.

## Status

Feature-complete and verified end-to-end: ingestion, retrieval, grounded LLM
answers with citations, and the full verification UI — plus demo hardening
(rate limiting, built-in sample document) for public hosting on
Railway + Vercel.

## License

MIT — see [LICENSE](LICENSE).
