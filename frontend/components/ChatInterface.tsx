"use client";

/**
 * ChatInterface — the left column once a document is ready:
 * exchange list, suggested questions, and the composer.
 */

import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import type { DocMeta, Exchange } from "@/app/page";
import type { QueryMode } from "@/lib/api";
import MessageBubble from "@/components/MessageBubble";
import { Dots, SendIcon } from "@/components/icons";
import { fadeUp, questionIn, spring } from "@/lib/motion";

// "Summarize" sets the mode explicitly; the backend also auto-detects
// summary-style wording for typed questions.
const SUGGESTED: { label: string; mode: QueryMode }[] = [
  { label: "Summarize this document", mode: "summary" },
  { label: "What are the key points?", mode: "auto" },
  { label: "Any dates or deadlines I should know?", mode: "auto" },
];

// Across the whole shelf there's no reading order to summarize, so the
// suggestions lean on retrieval instead.
const SUGGESTED_ALL: { label: string; mode: QueryMode }[] = [
  { label: "What are these documents about?", mode: "auto" },
  { label: "Any dates or deadlines I should know?", mode: "auto" },
];

interface ChatInterfaceProps {
  doc: DocMeta;
  /** True when the chat searches every ingested document, not just one. */
  allDocs: boolean;
  exchanges: Exchange[];
  pending: string | null;
  /** True while answer text is still arriving over SSE. */
  streaming: boolean;
  /** True while a question is in flight (searching or streaming the answer). */
  busy: boolean;
  error: string;
  selEx: number;
  selSrc: number;
  hot: number;
  onSelectExchange: (i: number) => void;
  onPickSource: (i: number, n: number) => void;
  onHoverSource: (n: number) => void;
  onAsk: (question: string, mode?: QueryMode) => void;
}

export default function ChatInterface({
  doc,
  allDocs,
  exchanges,
  pending,
  streaming,
  busy,
  error,
  selEx,
  selSrc,
  hot,
  onSelectExchange,
  onPickSource,
  onHoverSource,
  onAsk,
}: ChatInterfaceProps) {
  const [draft, setDraft] = useState("");
  const listRef = useRef<HTMLDivElement>(null);
  const reducedMotion = useReducedMotion();

  // New turn (question sent / answer started): scroll to the bottom smoothly.
  useEffect(() => {
    const el = listRef.current;
    if (el) {
      el.scrollTo({
        top: el.scrollHeight,
        behavior: reducedMotion ? "auto" : "smooth",
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [exchanges.length, pending]);

  // While streaming, keep the view pinned to the bottom — but only if the
  // user is already there, so manual scrolling isn't hijacked. Instant, not
  // smooth: per-delta smooth scrolls cancel each other and stutter.
  const lastLen = exchanges[exchanges.length - 1]?.response.answer.length ?? 0;
  useEffect(() => {
    if (!streaming) return;
    const el = listRef.current;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
    if (nearBottom) el.scrollTop = el.scrollHeight;
  }, [streaming, lastLen]);

  function submit(question: string, mode: QueryMode = "auto") {
    if (!question.trim() || busy) return;
    onAsk(question, mode);
    setDraft("");
  }

  const remaining = (allDocs ? SUGGESTED_ALL : SUGGESTED).filter(
    (s) => !exchanges.some((e) => e.question === s.label) && pending !== s.label,
  );

  return (
    <>
      <div ref={listRef} className="flex-1 overflow-y-auto px-4 pb-2 pt-5 sm:px-7">
        <div className="mx-auto flex max-w-[660px] flex-col gap-3.5">
          {exchanges.length === 0 && !pending && (
            <div className="mb-2 mt-10 text-center">
              <h2 className="mb-1.5 text-xl font-bold tracking-tight">
                {allDocs
                  ? `Read — ${doc.numChunks} passages across ${doc.numDocs} documents.`
                  : `Read — ${doc.numChunks} ${doc.numChunks === 1 ? "passage" : "passages"} ready.`}
              </h2>
              <p className="text-[13.5px] text-mute">
                {allDocs
                  ? "Ask anything — every answer says which document it came from."
                  : "Ask anything about your document, or start with one of these."}
              </p>
            </div>
          )}

          {exchanges.map((exchange, i) => (
            <MessageBubble
              key={i}
              exchange={exchange}
              numChunks={doc.numChunks}
              streaming={streaming && i === exchanges.length - 1}
              selected={selEx === i}
              selSrc={selSrc}
              hot={hot}
              onSelect={() => onSelectExchange(i)}
              onPickSource={(n) => onPickSource(i, n)}
              onHoverSource={(n) => selEx === i && onHoverSource(n)}
            />
          ))}

          {pending && (
            <>
              <motion.p
                initial={questionIn.initial}
                animate={questionIn.animate}
                transition={spring.gentle}
                className="max-w-[85%] self-end rounded-2xl rounded-br-md bg-ink px-4 py-2.5 text-sm leading-normal text-paper sm:max-w-[75%]"
              >
                {pending}
              </motion.p>
              <motion.div
                initial={fadeUp.initial}
                animate={fadeUp.animate}
                transition={{ ...spring.gentle, delay: 0.15 }}
                className="self-start px-0.5 py-1 text-[13px] text-mute"
              >
                Searching {doc.numChunks}{" "}
                {doc.numChunks === 1 ? "passage" : "passages"} <Dots />
              </motion.div>
            </>
          )}

          {error && (
            <p role="alert" className="self-start text-[12.5px] text-red-700">{error}</p>
          )}
        </div>
      </div>

      {/* composer */}
      <footer className="flex-shrink-0 px-4 pb-[max(1.25rem,env(safe-area-inset-bottom))] pt-2.5 sm:px-7">
        <div className="mx-auto max-w-[660px]">
          {remaining.length > 0 && (
            <div className="mb-2.5 flex flex-wrap gap-2">
              <AnimatePresence mode="popLayout" initial={true}>
                {remaining.map((s, i) => (
                  <motion.button
                    key={s.label}
                    layout
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.85 }}
                    transition={{ ...spring.gentle, delay: i * 0.05 }}
                    whileHover={{ y: -2, scale: 1.03 }}
                    whileTap={{ scale: 0.96 }}
                    onClick={() => submit(s.label, s.mode)}
                    className="rounded-full border border-line2 bg-white px-3.5 py-[7px] text-[12.5px] text-[#5d594f] transition-shadow hover:shadow-[0_3px_10px_rgba(70,58,35,0.08)]"
                  >
                    {s.label}
                  </motion.button>
                ))}
              </AnimatePresence>
            </div>
          )}
          <div className="flex items-center gap-2.5 rounded-full border border-line2 bg-white py-1.5 pl-5 pr-1.5 shadow-[0_2px_8px_rgba(70,58,35,0.06)] transition-shadow focus-within:shadow-[0_4px_16px_rgba(70,58,35,0.12)]">
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") submit(draft);
              }}
              placeholder={
                allDocs
                  ? "Ask across all your documents…"
                  : "Ask your document anything…"
              }
              aria-label="Your question"
              maxLength={2000}
              className="flex-1 border-none bg-transparent text-base text-ink outline-none placeholder:text-faint sm:text-sm"
            />
            <motion.button
              onClick={() => submit(draft)}
              disabled={!draft.trim() || busy}
              whileHover={!draft.trim() || busy ? undefined : { scale: 1.04 }}
              whileTap={!draft.trim() || busy ? undefined : { scale: 0.94 }}
              className="flex h-[38px] items-center gap-2 rounded-full bg-ink px-4 text-[13.5px] font-semibold text-paper transition-opacity disabled:opacity-40"
            >
              Ask <SendIcon size={14} />
            </motion.button>
          </div>
        </div>
      </footer>
    </>
  );
}
