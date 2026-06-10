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
