"use client";

/**
 * DocChat home — "Verify Side-by-side" layout.
 *
 * Left: upload / chat column. Right: verification panel showing the exact
 * passages the selected answer was built from, with a document spine marking
 * where each one sits. State for phase, exchanges, and passage selection is
 * lifted here so the chat and the panel stay in sync.
 */

import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { fade, spring } from "@/lib/motion";
import {
  askQuestionStream,
  deleteDocument,
  listDocuments,
  loadSampleDocument,
  uploadDocument,
  visibleSources,
  type DocumentInfo,
  type QueryMode,
  type QueryResponse,
} from "@/lib/api";
import ChatInterface from "@/components/ChatInterface";
import SourceList from "@/components/SourceList";
import UploadArea from "@/components/UploadArea";
import { DocGlyph } from "@/components/icons";

export type Phase = "empty" | "ingesting" | "ready";

export interface DocMeta {
  /** null = "all documents" mode: retrieval searches the whole shelf. */
  documentId: string | null;
  filename: string;
  numChunks: number;
  sizeLabel: string;
  /** Set in "all documents" mode: how many documents are being searched. */
  numDocs?: number;
}

export interface Exchange {
  question: string;
  response: QueryResponse;
}

function formatSize(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export default function Home() {
  const [phase, setPhase] = useState<Phase>("empty");
  const [step, setStep] = useState(0);
  const [pendingFile, setPendingFile] = useState<{ name: string; sizeLabel: string } | null>(null);
  const [doc, setDoc] = useState<DocMeta | null>(null);
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [pending, setPending] = useState<string | null>(null);
  // true while answer text is still arriving over SSE
  const [streaming, setStreaming] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [queryError, setQueryError] = useState("");
  // selection: which exchange / which of its sources the right panel shows.
  // selSrc/hot hold ORIGINAL source indices (so inline [Source N] pills and
  // the cited-only panel stay in sync even when some sources are hidden).
  const [selEx, setSelEx] = useState(-1);
  const [selSrc, setSelSrc] = useState(0);
  const [hot, setHot] = useState(-1);
  // <lg the verification panel is a bottom sheet; this drives its visibility
  const [sheetOpen, setSheetOpen] = useState(false);

  // documents already in the store, offered on the landing card
  const [savedDocs, setSavedDocs] = useState<DocumentInfo[]>([]);

  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
  // The in-flight answer, so leaving a chat stops it from writing into the next.
  const activeQuery = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      timers.current.forEach(clearTimeout);
      activeQuery.current?.abort();
    },
    [],
  );

  useEffect(() => {
    if (phase !== "empty") return;
    // Best-effort: the landing card just omits the list if this fails.
    listDocuments().then(setSavedDocs).catch(() => setSavedDocs([]));
  }, [phase]);

  function openSaved(d: DocumentInfo) {
    setDoc({
      documentId: d.document_id,
      filename: d.filename,
      numChunks: d.num_chunks,
      sizeLabel: "stored",
    });
    setPhase("ready");
  }

  function openAll() {
    // No document_id on queries = the backend searches every ingested doc.
    setDoc({
      documentId: null,
      filename: "All documents",
      numChunks: savedDocs.reduce((sum, d) => sum + d.num_chunks, 0),
      sizeLabel: `${savedDocs.length} documents`,
      numDocs: savedDocs.length,
    });
    setPhase("ready");
  }

  async function handleDeleteSaved(documentId: string) {
    setUploadError("");
    try {
      await deleteDocument(documentId);
      setSavedDocs((prev) => prev.filter((d) => d.document_id !== documentId));
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Delete failed.");
    }
  }

  async function handleFile(file: File) {
    if (phase === "ingesting") return;
    setUploadError("");
    setPendingFile({ name: file.name, sizeLabel: formatSize(file.size) });
    setPhase("ingesting");
    // The backend ingests in one request; advance the step labels while it runs.
    setStep(0);
    timers.current.push(setTimeout(() => setStep(1), 900));
    timers.current.push(setTimeout(() => setStep(2), 1900));
    try {
      const res = await uploadDocument(file);
      setDoc({
        documentId: res.document_id,
        filename: res.filename,
        numChunks: res.num_chunks,
        sizeLabel: formatSize(file.size),
      });
      setPhase("ready");
    } catch (err) {
      timers.current.forEach(clearTimeout);
      timers.current = [];
      setPhase("empty");
      setPendingFile(null);
      setUploadError(err instanceof Error ? err.message : "Upload failed.");
    }
  }

  async function handleSample() {
    if (phase === "ingesting") return;
    setUploadError("");
    setPendingFile({ name: "Sample lease agreement", sizeLabel: "built-in" });
    setPhase("ingesting");
    setStep(0);
    timers.current.push(setTimeout(() => setStep(1), 900));
    timers.current.push(setTimeout(() => setStep(2), 1900));
    try {
      const res = await loadSampleDocument();
      setDoc({
        documentId: res.document_id,
        filename: res.filename,
        numChunks: res.num_chunks,
        sizeLabel: "built-in",
      });
      setPhase("ready");
    } catch (err) {
      timers.current.forEach(clearTimeout);
      timers.current = [];
      setPhase("empty");
      setPendingFile(null);
      setUploadError(err instanceof Error ? err.message : "Sample failed to load.");
    }
  }

  async function handleAsk(q: string, mode: QueryMode = "auto") {
    const question = q.trim();
    if (!question || pending || streaming || !doc) return;
    setQueryError("");
    setPending(question);
    // Prior turns let the backend resolve follow-ups ("what about cats?").
    // The backend uses the last few; failed exchanges have no answer to send.
    const history = exchanges
      .filter((e) => e.response.answer)
      .slice(-4)
      .map((e) => ({ question: e.question, answer: e.response.answer }));
    const controller = new AbortController();
    activeQuery.current = controller;
    const index = exchanges.length;
    try {
      await askQuestionStream(
        question,
        doc.documentId,
        history,
        {
          onSources: (sources, model, responseMode) => {
            // Sources arrive before any answer text: swap the "searching"
            // bubble for a live exchange and stream the answer into it.
            setPending(null);
            setStreaming(true);
            setExchanges((prev) => [
              ...prev,
              {
                question,
                response: {
                  answer: "",
                  sources,
                  cited: [],
                  highlights: [],
                  model,
                  mode: responseMode,
                },
              },
            ]);
            setSelEx(index);
            setSelSrc(0);
            setHot(-1);
          },
          onDelta: (text) => {
            setExchanges((prev) =>
              prev.map((e, i) =>
                i === prev.length - 1
                  ? {
                      ...e,
                      response: { ...e.response, answer: e.response.answer + text },
                    }
                  : e,
              ),
            );
          },
          onDone: (cited, highlights) => {
            // The finished answer reveals which sources it cited and which
            // of their sentences back it: narrow the panel to those sources
            // and select the first one.
            setExchanges((prev) =>
              prev.map((e, i) =>
                i === prev.length - 1
                  ? { ...e, response: { ...e.response, cited, highlights } }
                  : e,
              ),
            );
            if (cited.length) setSelSrc(cited[0]);
          },
        },
        mode,
        controller.signal,
      );
    } catch (err) {
      if (controller.signal.aborted) return;
      setQueryError(err instanceof Error ? err.message : "Query failed.");
    } finally {
      // An aborted query no longer owns this state — a new chat might.
      if (!controller.signal.aborted) {
        setPending(null);
        setStreaming(false);
      }
    }
  }

  function reset() {
    activeQuery.current?.abort();
    timers.current.forEach(clearTimeout);
    timers.current = [];
    setPhase("empty");
    setStep(0);
    setPendingFile(null);
    setDoc(null);
    setExchanges([]);
    setPending(null);
    setStreaming(false);
    setUploadError("");
    setQueryError("");
    setSelEx(-1);
    setSelSrc(0);
    setHot(-1);
    setSheetOpen(false);
  }

  const current = selEx >= 0 ? exchanges[selEx] : null;
  const allDocs = doc != null && doc.documentId === null;
  // Passages cited by *other* answers — faint ticks on the spine. The spine
  // only makes sense within one document, so skip it in all-documents mode.
  const ghosts = allDocs
    ? []
    : exchanges
        .filter((_, i) => i !== selEx)
        .flatMap((e) => visibleSources(e.response).map(({ source }) => source.chunk_index));

  return (
    <div className="flex h-dvh flex-col overflow-hidden">
      {/* ── top bar ── */}
      <header className="flex h-16 flex-shrink-0 items-center gap-2.5 border-b border-line bg-paper px-4 sm:px-6">
        <DocGlyph size={24} />
        <span className="text-base font-bold tracking-tight">DocChat</span>
        <span className="ml-1.5 hidden text-[11px] tracking-wide text-faint sm:inline">
          answers you can check
        </span>
        <AnimatePresence>
          {phase === "ready" && doc && (
            <motion.div
              initial={{ opacity: 0, x: 12 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 12, transition: fade }}
              transition={spring.gentle}
              className="ml-auto flex items-center gap-2.5"
            >
              <span className="inline-flex items-center gap-2 rounded-full border border-line2 bg-white px-3.5 py-[7px] text-[12.5px] font-medium text-[#5d594f]">
                <span className="h-[7px] w-[7px] rounded-full bg-leaf" />
                <span className="max-w-[110px] truncate sm:max-w-[200px]">{doc.filename}</span>
                <span className="hidden font-normal text-faint sm:inline">
                  {doc.numChunks} {doc.numChunks === 1 ? "passage" : "passages"}
                  {doc.numDocs != null && ` · ${doc.numDocs} documents`}
                </span>
              </span>
              <motion.button
                onClick={reset}
                whileHover={{ scale: 1.03 }}
                whileTap={{ scale: 0.96 }}
                className="rounded-full border border-line2 px-3.5 py-[7px] text-[12.5px] font-semibold text-[#5d594f] transition-colors hover:bg-white"
              >
                New document
              </motion.button>
            </motion.div>
          )}
        </AnimatePresence>
      </header>

      {/* ── body: chat left, verification panel right ── */}
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={phase === "ready" ? "chat" : phase}
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={fade}
            className="flex min-h-0 min-w-0 flex-1 flex-col"
          >
          {phase !== "ready" ? (
            <UploadArea
              phase={phase}
              step={step}
              pendingFile={pendingFile}
              error={uploadError}
              saved={savedDocs}
              onFile={handleFile}
              onSample={handleSample}
              onOpenSaved={openSaved}
              onOpenAll={openAll}
              onDeleteSaved={handleDeleteSaved}
            />
          ) : (
            <ChatInterface
              doc={doc!}
              allDocs={allDocs}
              exchanges={exchanges}
              pending={pending}
              streaming={streaming}
              busy={!!pending || streaming}
              error={queryError}
              selEx={selEx}
              selSrc={selSrc}
              hot={hot}
              onSelectExchange={(i) => {
                setSelEx(i);
                setSelSrc(visibleSources(exchanges[i].response)[0]?.n ?? 0);
                setHot(-1);
                setSheetOpen(true);
              }}
              onPickSource={(i, n) => {
                setSelEx(i);
                setSelSrc(n);
                setSheetOpen(true);
              }}
              onHoverSource={setHot}
              onAsk={handleAsk}
            />
          )}
          </motion.div>
        </AnimatePresence>

        <AnimatePresence>
          {sheetOpen && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={fade}
              className="fixed inset-0 z-30 bg-ink/25 lg:hidden"
              onClick={() => setSheetOpen(false)}
            />
          )}
        </AnimatePresence>
        <SourceList
          current={current}
          allDocs={allDocs}
          selEx={selEx}
          numChunks={doc?.numChunks ?? 0}
          selSrc={selSrc}
          hot={hot}
          ghosts={ghosts}
          open={sheetOpen}
          onClose={() => setSheetOpen(false)}
          onPick={setSelSrc}
          onHover={setHot}
        />
      </div>
    </div>
  );
}
