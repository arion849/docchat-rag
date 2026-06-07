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

  async function handleFile(_file: File) {
    // TODO:
    //   setStatus("Uploading...");
    //   const res = await uploadDocument(_file);
    //   onUploaded(res.document_id);
    //   setStatus(`Ingested ${res.filename} (${res.num_chunks} chunks).`);
    setStatus("Upload not implemented yet.");
  }

  return (
    <section className="rounded-lg border border-dashed border-gray-300 bg-white p-6 text-center">
      <p className="text-sm text-gray-600">
        Drop a PDF or TXT file here, or click to choose.
      </p>
      <input
        type="file"
        accept=".pdf,.txt"
        className="mt-3 text-sm"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) void handleFile(f);
        }}
      />
      {status && <p className="mt-3 text-xs text-gray-500">{status}</p>}
    </section>
  );
}
