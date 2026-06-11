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

/** "auto" lets the backend detect summary-style questions itself. */
export type QueryMode = "auto" | "summary";

export interface SourceChunk {
  text: string;
  score: number | null; // null in summary mode (no similarity ranking)
  chunk_index: number;
  document_id: string;
  filename: string | null; // names the document in cross-document answers
  page: number | null; // 1-based page number, PDFs only
}

export interface ChatTurn {
  question: string;
  answer: string;
}

export interface QueryResponse {
  answer: string;
  sources: SourceChunk[];
  /** Indices into `sources` the answer actually cited; empty = none parsed. */
  cited: number[];
  /**
   * Parallel to `sources`: [start, end) character spans of the sentences in
   * each passage that back the answer, for highlighting.
   */
  highlights: number[][][];
  model: string;
  mode: "qa" | "summary";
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

/**
 * The sources worth showing for an answer, keeping each one's original
 * index `n` so inline [Source N] pills keep pointing at the right passage.
 * Falls back to all retrieved sources when the answer cited nothing.
 */
export function visibleSources(
  response: QueryResponse,
): { source: SourceChunk; n: number }[] {
  const indices = response.cited?.length
    ? response.cited
    : response.sources.map((_, i) => i);
  return indices
    .filter((n) => n >= 0 && n < response.sources.length)
    .map((n) => ({ source: response.sources[n], n }));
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
  mode: QueryMode = "auto",
): Promise<QueryResponse> {
  const res = await fetch(`${BASE_URL}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, document_id: documentId, history, mode }),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
}

export interface StreamHandlers {
  /** Retrieved passages + model + mode; arrives once, before any answer text. */
  onSources: (
    sources: SourceChunk[],
    model: string,
    mode: "qa" | "summary",
  ) => void;
  /** A fragment of answer text, in order. */
  onDelta: (text: string) => void;
  /**
   * Indices of the sources the finished answer cited, plus per-source
   * highlight spans for the supporting sentences; arrives last.
   */
  onDone?: (cited: number[], highlights: number[][][]) => void;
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
  if (event === "sources")
    handlers.onSources(parsed.sources, parsed.model, parsed.mode ?? "qa");
  else if (event === "delta") handlers.onDelta(parsed.text);
  else if (event === "done")
    handlers.onDone?.(parsed.cited ?? [], parsed.highlights ?? []);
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
  mode: QueryMode = "auto",
): Promise<void> {
  const res = await fetch(`${BASE_URL}/query/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, document_id: documentId, history, mode }),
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
