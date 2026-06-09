"use client";

/**
 * UploadArea — drag/drop or click to upload a PDF/TXT file.
 * Calls the backend, then reports the resulting document_id upward.
 */

import { useState } from "react";
import { uploadDocument } from "@/lib/api";

interface UploadAreaProps {
  onUploaded: (documentId: string) => void;
}

export default function UploadArea({ onUploaded }: UploadAreaProps) {
  const [status, setStatus] = useState<string>("");
  const [error, setError] = useState<string>("");
  const [uploading, setUploading] = useState(false);

  async function handleFile(file: File) {
    setUploading(true);
    setError("");
    setStatus(`Uploading ${file.name}...`);
    try {
      const res = await uploadDocument(file);
      onUploaded(res.document_id);
      setStatus(`Ingested ${res.filename} (${res.num_chunks} chunks). Ask away!`);
    } catch (err) {
      setStatus("");
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  return (
    <section className="rounded-lg border border-dashed border-gray-300 bg-white p-6 text-center">
      <p className="text-sm text-gray-600">
        Drop a PDF or TXT file here, or click to choose.
      </p>
      <input
        type="file"
        accept=".pdf,.txt"
        disabled={uploading}
        className="mt-3 text-sm disabled:opacity-40"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void handleFile(f);
        }}
      />
      {status && <p className="mt-3 text-xs text-gray-500">{status}</p>}
      {error && <p className="mt-3 text-xs text-red-600">{error}</p>}
    </section>
  );
}
