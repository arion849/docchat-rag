/**
 * Thin client for the DocChat backend.
 * Base URL comes from NEXT_PUBLIC_API_BASE_URL (see .env.local.example).
 */

/** Ensure the base URL has a scheme (a bare host would be fetched as a relative path). */
function normalizeBaseUrl(raw: string): string {
  const url = raw.trim().replace(/\/+$/, "");
  return /^https?:\/\//.test(url) ? url : `https://${url}`;
}

const BASE_URL = normalizeBaseUrl(
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000",
);

export interface SourceChunk {
  text: string;
  score: number;
  chunk_index: number;
  document_id: string;
}

export interface ChatTurn {
  question: string;
  answer: string;
}

export interface QueryResponse {
  answer: string;
  sources: SourceChunk[];
  model: string;
}

export interface UploadResponse {
  document_id: string;
  filename: string;
  num_chunks: number;
}

export interface DocumentInfo {
  document_id: string;
  filename: string;
  num_chunks: number;
}

/** Extract a readable message from a FastAPI error response. */
async function errorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    return JSON.stringify(body.detail ?? body);
  } catch {
    return `Request failed (${res.status})`;
  }
}

/** Upload a PDF/DOCX/TXT file for ingestion. */
export async function uploadDocument(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE_URL}/documents/upload`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
}

/** Ingest the server's built-in sample document (idempotent). */
export async function loadSampleDocument(): Promise<UploadResponse> {
  const res = await fetch(`${BASE_URL}/documents/sample`, { method: "POST" });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
}

/** List the ingested documents, newest first. */
export async function listDocuments(): Promise<DocumentInfo[]> {
  const res = await fetch(`${BASE_URL}/documents`);
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
}

/** Delete a document and all of its passages. */
export async function deleteDocument(documentId: string): Promise<void> {
  const res = await fetch(`${BASE_URL}/documents/${documentId}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await errorMessage(res));
}

/** Ask a question against an ingested document, with prior turns for follow-ups. */
export async function askQuestion(
  question: string,
  documentId: string | null,
  history: ChatTurn[] = [],
): Promise<QueryResponse> {
  const res = await fetch(`${BASE_URL}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, document_id: documentId, history }),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
}

export interface StreamHandlers {
  /** Retrieved passages + model name; arrives once, before any answer text. */
  onSources: (sources: SourceChunk[], model: string) => void;
  /** A fragment of answer text, in order. */
  onDelta: (text: string) => void;
}

function dispatchSseBlock(block: string, handlers: StreamHandlers): void {
  let event = "";
  let data = "";
  for (const line of block.split("\n")) {
    if (line.startsWith("event: ")) event = line.slice(7);
    else if (line.startsWith("data: ")) data = line.slice(6);
  }
  if (!event || !data) return;
  const parsed = JSON.parse(data);
  if (event === "sources") handlers.onSources(parsed.sources, parsed.model);
  else if (event === "delta") handlers.onDelta(parsed.text);
  else if (event === "error") throw new Error(parsed.detail);
}

/**
 * Ask a question and stream the answer over SSE (POST /query/stream).
 * Resolves when the stream ends; rejects on HTTP or in-stream errors.
 */
export async function askQuestionStream(
  question: string,
  documentId: string | null,
  history: ChatTurn[],
  handlers: StreamHandlers,
): Promise<void> {
  const res = await fetch(`${BASE_URL}/query/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, document_id: documentId, history }),
  });
  if (!res.ok || !res.body) throw new Error(await errorMessage(res));

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    // SSE events are blank-line separated; anything after the last
    // separator is an incomplete event kept for the next read.
    let sep;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      dispatchSseBlock(block, handlers);
    }
  }
}
