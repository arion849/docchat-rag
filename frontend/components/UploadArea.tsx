"use client";

/**
 * UploadArea — the left column before a document is ready.
 * Empty phase: drag/drop card plus the already-ingested document list.
 * Ingesting phase: staged progress card.
 */

import { useRef, useState } from "react";
import type { Phase } from "@/app/page";
import type { DocumentInfo } from "@/lib/api";
import { DocGlyph } from "@/components/icons";

const INGEST_STEPS = [
  "Reading your document…",
  "Splitting it into passages…",
  "Learning what's inside…",
];

interface UploadAreaProps {
  phase: Phase;
  step: number;
  pendingFile: { name: string; sizeLabel: string } | null;
  error: string;
  saved: DocumentInfo[];
  onFile: (file: File) => void;
  onSample: () => void;
  onOpenSaved: (doc: DocumentInfo) => void;
  onOpenAll: () => void;
  onDeleteSaved: (documentId: string) => void;
}

export default function UploadArea({
  phase,
  step,
  pendingFile,
  error,
  saved,
  onFile,
  onSample,
  onOpenSaved,
  onOpenAll,
  onDeleteSaved,
}: UploadAreaProps) {
  const [drag, setDrag] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  return (
    <div className="flex flex-1 items-center justify-center p-4 sm:p-6">
      {phase === "empty" ? (
        <div className="flex w-[460px] max-w-full flex-col">
        <div
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDrag(true);
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDrag(false);
            const f = e.dataTransfer.files?.[0];
            if (f) onFile(f);
          }}
          className={`w-full cursor-pointer rounded-2xl border-2 border-dashed p-7 text-center transition-all sm:p-12 ${
            drag ? "border-ink bg-[#fffdf7]" : "border-[#ddd5c4] bg-white"
          }`}
        >
          <span className="inline-block">
            <DocGlyph size={46} />
          </span>
          <h2 className="mb-2 mt-4 text-[22px] font-bold tracking-tight">
            Drop your document here
          </h2>
          <p className="mb-6 text-sm leading-relaxed text-[#7d7869]">
            A lease, a manual, an insurance policy — any PDF, DOCX, or TXT.
            <br />
            Ask it anything; every answer shows its receipts.
          </p>
          <span className="inline-block rounded-full bg-ink px-6 py-3 text-sm font-semibold text-paper">
            Choose a file
          </span>
          <button
            onClick={(e) => {
              // The surrounding card opens the file picker on click.
              e.stopPropagation();
              onSample();
            }}
            className="mt-4 block w-full text-[13px] font-semibold text-[#7d7869] underline underline-offset-4 hover:text-ink"
          >
            No document handy? Try a sample lease
          </button>
          {error && (
            <p className="mt-5 text-[12.5px] leading-snug text-red-700">
              {error}
            </p>
          )}
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.docx,.txt"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) onFile(f);
              e.target.value = "";
            }}
          />
        </div>

        {saved.length > 0 && (
          <div className="mt-4 w-full rounded-2xl border border-line bg-white px-3 py-3">
            <div className="mb-1.5 px-2 text-[11px] font-semibold uppercase tracking-wide text-faint">
              Already on the shelf
            </div>
            <ul className="flex flex-col">
              {saved.map((d) => (
                <li key={d.document_id} className="flex items-center gap-1">
                  <button
                    onClick={() => onOpenSaved(d)}
                    className="flex min-w-0 flex-1 items-center gap-2.5 rounded-lg px-2 py-2 text-left transition-colors hover:bg-[#faf7f1]"
                  >
                    <DocGlyph size={20} />
                    <span className="truncate text-[13.5px] font-medium">
                      {d.filename}
                    </span>
                    <span className="ml-auto flex-shrink-0 text-[11.5px] text-faint">
                      {d.num_chunks} passages
                    </span>
                  </button>
                  <button
                    onClick={() => onDeleteSaved(d.document_id)}
                    aria-label={`Delete ${d.filename}`}
                    title="Delete this document"
                    className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full text-[13px] text-faint transition-colors hover:bg-[#f3eee1] hover:text-ink"
                  >
                    ✕
                  </button>
                </li>
              ))}
            </ul>
            {saved.length >= 2 && (
              <button
                onClick={onOpenAll}
                className="mt-1.5 w-full rounded-lg border border-dashed border-line2 px-2 py-2 text-[12.5px] font-semibold text-[#5d594f] transition-colors hover:bg-[#faf7f1] hover:text-ink"
              >
                Ask across all {saved.length} documents
              </button>
            )}
          </div>
        )}
        </div>
      ) : (
        <div className="w-[460px] max-w-full rounded-2xl border border-line bg-white px-6 py-7 sm:px-9 sm:py-8">
          <div className="mb-5 flex items-center gap-3">
            <DocGlyph size={32} />
            <div className="min-w-0">
              <div className="truncate text-[14.5px] font-semibold">
                {pendingFile?.name}
              </div>
              <div className="text-xs text-mute">{pendingFile?.sizeLabel}</div>
            </div>
          </div>
          <div className="flex flex-col gap-3">
            {INGEST_STEPS.map((label, i) => (
              <div
                key={i}
                className={`flex items-center gap-3 text-[13.5px] transition-colors ${
                  i <= step ? "text-ink" : "text-[#b9b3a4]"
                }`}
              >
                <span
                  className={`inline-flex h-[17px] w-[17px] flex-shrink-0 items-center justify-center rounded-full text-[10px] text-white transition-colors ${
                    i < step ? "bg-leaf" : i === step ? "bg-hl" : "bg-sand"
                  }`}
                >
                  {i < step ? "✓" : ""}
                </span>
                {label}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
