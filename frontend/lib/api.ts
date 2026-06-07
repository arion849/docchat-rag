/**
 * Thin client for the DocChat backend.
 * Base URL comes from NEXT_PUBLIC_API_BASE_URL (see .env.local.example).
 */

const BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export interface SourceChunk {
  text: string;
  score: number;
  chunk_index: number;
  document_id: string;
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

/** Upload a PDF/TXT file for ingestion. TODO: implement fetch + error handling. */
export async function uploadDocument(_file: File): Promise<UploadResponse> {
  // const form = new FormData();
  // form.append("file", _file);
  // const res = await fetch(`${BASE_URL}/documents/upload`, { method: "POST", body: form });
  // if (!res.ok) throw new Error(await res.text());
  // return res.json();
  throw new Error("Not implemented yet.");
}

/** Ask a question against an ingested document. TODO: implement. */
export async function askQuestion(
  _question: string,
  _documentId: string | null,
): Promise<QueryResponse> {
  // const res = await fetch(`${BASE_URL}/query`, {
  //   method: "POST",
  //   headers: { "Content-Type": "application/json" },
  //   body: JSON.stringify({ question: _question, document_id: _documentId }),
  // });
  // if (!res.ok) throw new Error(await res.text());
  // return res.json();
  throw new Error("Not implemented yet.");
}
