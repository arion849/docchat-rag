"use client";

/**
 * UploadArea — the left column before a document is ready.
 * Empty phase: drag/drop card plus the already-ingested document list,
 * staged entrance over ambient drifting color blobs.
 * Ingesting phase: staged progress card with a filling rail.
 */

import { useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import type { Phase } from "@/app/page";
import type { DocumentInfo } from "@/lib/api";
import { DocGlyph } from "@/components/icons";
import { landingContainer, landingItem, spring } from "@/lib/motion";

const INGEST_STEPS = [
  "Reading your document…",
  "Splitting it into passages…",
  "Learning what's inside…",
];

/** Slow-drifting blurred color fields behind the landing card. */
function AmbientBlobs() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0">
      <motion.div
        animate={{ x: [0, 36, 0], y: [0, -24, 0] }}
        transition={{ repeat: Infinity, duration: 16, ease: "easeInOut" }}
        className="absolute -left-24 top-[12%] h-[340px] w-[340px] rounded-full bg-hl/25 blur-3xl"
      />
      <motion.div
        animate={{ x: [0, -30, 0], y: [0, 28, 0] }}
        transition={{ repeat: Infinity, duration: 20, ease: "easeInOut" }}
        className="absolute -right-20 bottom-[10%] h-[380px] w-[380px] rounded-full bg-sand blur-3xl"
      />
      <motion.div
        animate={{ x: [0, 24, 0], y: [0, 18, 0] }}
        transition={{ repeat: Infinity, duration: 14, ease: "easeInOut" }}
        className="absolute left-[38%] -top-28 h-[300px] w-[300px] rounded-full bg-leaf/10 blur-3xl"
      />
    </div>
  );
}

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
    <div className="relative flex flex-1 items-center justify-center overflow-hidden p-4 sm:p-6">
      {phase === "empty" ? (
        <>
        <AmbientBlobs />
        <motion.div
          variants={landingContainer}
          initial="initial"
          animate="animate"
          className="relative flex w-[460px] max-w-full flex-col"
        >
        <motion.div variants={landingItem}>
        <motion.div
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
          animate={{ scale: drag ? 1.02 : 1 }}
          whileHover={{ y: -2 }}
          transition={spring.gentle}
          className={`w-full cursor-pointer rounded-2xl border-2 border-dashed p-7 text-center transition-[border-color,background-color,box-shadow] hover:shadow-[0_10px_32px_rgba(70,58,35,0.1)] sm:p-12 ${
            drag
              ? "border-ink bg-[#fffdf7] shadow-[0_10px_32px_rgba(70,58,35,0.12)]"
              : "border-[#ddd5c4] bg-white"
          }`}
        >
          <motion.span
            initial={{ scale: 0.6, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ ...spring.pop, delay: 0.15 }}
            className="inline-block"
          >
            <motion.span
              animate={{ y: [0, -5, 0] }}
              transition={{ repeat: Infinity, duration: 4, ease: "easeInOut", delay: 1 }}
              className="inline-block"
            >
              <DocGlyph size={46} />
            </motion.span>
          </motion.span>
          <h2 className="mb-2 mt-4 text-[26px] font-bold leading-tight tracking-tight sm:text-[28px]">
            Drop your document here
          </h2>
          <p className="mb-6 text-sm leading-relaxed text-[#7d7869]">
            A lease, a manual, an insurance policy — any PDF, DOCX, or TXT.
            <br />
            Ask it anything; every answer{" "}
            <span className="relative inline-block whitespace-nowrap">
              <motion.span
                aria-hidden
                initial={{ scaleX: 0 }}
                animate={{ scaleX: 1 }}
                transition={{ delay: 0.6, duration: 0.45, ease: "easeOut" }}
                className="absolute -inset-x-0.5 bottom-px h-[48%] origin-left rounded-sm bg-hl/80"
              />
              <span className="relative font-semibold text-ink">shows its receipts.</span>
            </span>
          </p>
          <span className="inline-block rounded-full bg-ink px-6 py-3 text-sm font-semibold text-paper shadow-[0_3px_12px_rgba(38,35,30,0.25)] transition-transform hover:scale-[1.04] active:scale-[0.97]">
            Choose a file
          </span>
          <button
            onClick={(e) => {
              // The surrounding card opens the file picker on click.
              e.stopPropagation();
              onSample();
            }}
            className="mt-4 block w-full text-[13px] font-semibold text-[#7d7869] underline underline-offset-4 transition-colors hover:text-ink"
          >
            No document handy? Try a sample lease
          </button>
          <p className="mt-4 text-[11.5px] leading-snug text-mute">
            Only this browser can see your uploads. They&apos;re deleted after
            about 24 hours. Passages are sent to an AI provider to answer you.
          </p>
          {error && (
            <p role="alert" className="mt-5 text-[12.5px] leading-snug text-red-700">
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
        </motion.div>
        </motion.div>

        {saved.length > 0 && (
          <motion.div
            variants={landingItem}
            className="mt-4 w-full rounded-2xl border border-line bg-white px-3 py-3"
          >
            <div className="mb-1.5 px-2 text-[11px] font-semibold uppercase tracking-wide text-faint">
              Already on the shelf
            </div>
            <ul className="flex flex-col">
              <AnimatePresence mode="popLayout" initial={false}>
                {saved.map((d) => (
                  <motion.li
                    key={d.document_id}
                    layout
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0, x: -16, height: 0 }}
                    transition={spring.gentle}
                    className="flex items-center gap-1 overflow-hidden"
                  >
                    <button
                      onClick={() => onOpenSaved(d)}
                      className="flex min-w-0 flex-1 items-center gap-2.5 rounded-lg px-2 py-2 text-left transition-colors hover:bg-[#faf7f1]"
                    >
                      <DocGlyph size={20} />
                      <span className="truncate text-[13.5px] font-medium">
                        {d.filename}
                      </span>
                      <span className="ml-auto flex-shrink-0 text-[11.5px] text-faint">
                        {d.num_chunks} {d.num_chunks === 1 ? "passage" : "passages"}
                      </span>
                    </button>
                    {!d.is_sample && (
                      <button
                        onClick={() => onDeleteSaved(d.document_id)}
                        aria-label={`Delete ${d.filename}`}
                        title="Delete this document"
                        className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full text-[13px] text-faint transition-all hover:bg-[#f3eee1] hover:text-ink active:scale-90"
                      >
                        ✕
                      </button>
                    )}
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
            {saved.length >= 2 && (
              <button
                onClick={onOpenAll}
                className="mt-1.5 w-full rounded-lg border border-dashed border-line2 px-2 py-2 text-[12.5px] font-semibold text-[#5d594f] transition-all hover:bg-[#faf7f1] hover:text-ink active:scale-[0.98]"
              >
                Ask across all {saved.length} documents
              </button>
            )}
          </motion.div>
        )}
        </motion.div>
        </>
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
          <div className="relative flex flex-col gap-3">
            {/* Rail connecting the step circles, filling as steps complete */}
            <div
              aria-hidden
              className="absolute bottom-[8px] left-[7.5px] top-[8px] w-[2px] rounded-full bg-sand"
            >
              <motion.div
                initial={{ height: "0%" }}
                animate={{
                  height: `${(step / (INGEST_STEPS.length - 1)) * 100}%`,
                }}
                transition={spring.gentle}
                className="w-full rounded-full bg-leaf"
              />
            </div>
            {INGEST_STEPS.map((label, i) => (
              <div
                key={i}
                className={`relative flex items-center gap-3 text-[13.5px] transition-colors ${
                  i <= step ? "text-ink" : "text-[#b9b3a4]"
                }`}
              >
                <motion.span
                  animate={i === step ? { scale: [1, 1.18, 1] } : { scale: 1 }}
                  transition={
                    i === step
                      ? { repeat: Infinity, duration: 1.4, ease: "easeInOut" }
                      : spring.gentle
                  }
                  className={`inline-flex h-[17px] w-[17px] flex-shrink-0 items-center justify-center rounded-full text-[10px] text-white transition-colors ${
                    i < step ? "bg-leaf" : i === step ? "bg-hl" : "bg-sand"
                  }`}
                >
                  {i < step && (
                    <motion.span
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      transition={spring.pop}
                    >
                      ✓
                    </motion.span>
                  )}
                </motion.span>
                {label}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
