"use client";

/**
 * SourceList — the verification panel. Shows the passages the selected
 * answer cited (all retrieved ones if it cited none), with a document spine
 * marking where each passage sits in the document, and the sentences the
 * answer drew from highlighted inside each passage. Faint ticks mark
 * passages cited by other answers. Passage numbers are the sources'
 * original indices so they match the inline [Source N] pills in the answer.
 * In all-documents mode the spine (a single document's geography) gives way
 * to a per-passage document label.
 */

import { AnimatePresence, motion } from "motion/react";
import type { Exchange } from "@/app/page";
import { visibleSources, type SourceChunk } from "@/lib/api";
import { spring } from "@/lib/motion";

// Thresholds tuned for MiniLM cosine similarity (real scores run lower
// than the design mock's).
function matchLabel(score: number): string {
  if (score >= 0.5) return "Strong match";
  if (score >= 0.3) return "Good match";
  return "Related";
}

function pct(score: number): number {
  return Math.round(Math.max(0, Math.min(1, score)) * 100);
}

/** Passage text with the answer-supporting sentences marked. */
function Highlighted({ text, spans }: { text: string; spans: number[][] }) {
  if (!spans.length) return <>{text}</>;
  const nodes: React.ReactNode[] = [];
  let last = 0;
  for (const [start, end] of spans) {
    if (start > last) nodes.push(text.slice(last, start));
    nodes.push(
      <mark key={start} className="rounded-[3px] bg-hl/60 px-px text-inherit">
        {text.slice(start, end)}
      </mark>,
    );
    last = end;
  }
  nodes.push(text.slice(last));
  return <>{nodes}</>;
}

// Collapsed passage text height: 2 lines × 13px × 1.625 (leading-relaxed).
const COLLAPSED_PX = 42;

function Spine({
  items,
  ghosts,
  numChunks,
  activeIdx,
  hotIdx,
  onPick,
  onHover,
}: {
  items: { source: SourceChunk; n: number }[];
  ghosts: number[];
  numChunks: number;
  activeIdx: number;
  hotIdx: number;
  onPick: (n: number) => void;
  onHover: (n: number) => void;
}) {
  const total = Math.max(numChunks, 1);
  return (
    <div className="relative w-[30px] flex-shrink-0">
      <div className="absolute bottom-0 top-0 left-[13px] w-1 rounded-sm bg-[#eee8da]" />
      {ghosts.map((chunkIndex, i) => (
        <div
          key={`g${i}`}
          className="dc-fade absolute left-[10px] h-[3px] w-[10px] rounded-sm bg-tick"
          style={{ top: `calc(${(chunkIndex / total) * 100}% - 1px)` }}
        />
      ))}
      {items.map(({ source, n }, index) => {
        const active = n === activeIdx;
        const hot = n === hotIdx;
        return (
          // Outer span: staggered pop-in on mount; position moves via CSS
          // (motion interpolates calc() poorly). Inner button: instant
          // active/hover scale, undelayed.
          <motion.span
            key={n}
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ ...spring.pop, delay: index * 0.05 }}
            style={{ top: `calc(${(source.chunk_index / total) * 100}% - 10px)` }}
            className="absolute left-[5px] z-10 block h-5 w-5 transition-[top] duration-300 ease-out"
          >
            <motion.button
              animate={{ scale: active ? 1.25 : 1 }}
              transition={spring.pop}
              whileHover={{ scale: active ? 1.25 : 1.15 }}
              onClick={() => onPick(n)}
              onMouseEnter={() => onHover(n)}
              onMouseLeave={() => onHover(-1)}
              title={`Passage ${source.chunk_index + 1} of ${total}`}
              className={`flex h-5 w-5 items-center justify-center rounded-full border-2 text-[10px] font-bold text-ink transition-colors ${
                active
                  ? "border-ink bg-hl"
                  : hot
                    ? "border-[#bdb5a0] bg-white"
                    : "border-tick bg-white"
              }`}
            >
              {n + 1}
            </motion.button>
          </motion.span>
        );
      })}
      <span className="absolute -top-[19px] left-0 text-[9.5px] tracking-wider text-faint">
        start
      </span>
      <span className="absolute -bottom-[19px] left-0 text-[9.5px] tracking-wider text-faint">
        end
      </span>
    </div>
  );
}

function Passage({
  s,
  n,
  spans,
  allDocs,
  index,
  numChunks,
  active,
  hot,
  onClick,
  onHover,
}: {
  s: SourceChunk;
  n: number;
  spans: number[][];
  allDocs: boolean;
  /** Position in the visible column — drives the staggered entrance. */
  index: number;
  numChunks: number;
  active: boolean;
  hot: boolean;
  onClick: () => void;
  onHover: (n: number) => void;
}) {
  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.96 }}
      transition={{ ...spring.gentle, delay: index * 0.06 }}
      onClick={onClick}
      onMouseEnter={() => onHover(n)}
      onMouseLeave={() => onHover(-1)}
      className={`cursor-pointer rounded-xl bg-white p-[13px] px-[15px] text-[13px] leading-relaxed transition-[border-color,box-shadow,color] ${
        active
          ? "border-[1.5px] border-ink text-[#33302a]"
          : hot
            ? "border border-[#cfc7b0] text-[#75705f] shadow-[0_2px_10px_rgba(70,58,35,0.08)]"
            : "border border-line text-[#75705f]"
      }`}
    >
      <div className="mb-1.5 flex items-center gap-2 text-[11px] font-semibold text-faint">
        <span
          className={`inline-flex h-[17px] w-[17px] items-center justify-center rounded-full border-[1.5px] text-[9.5px] text-ink transition-colors ${
            active ? "border-ink bg-hl" : "border-tick bg-transparent"
          }`}
        >
          {n + 1}
        </span>
        <span className="min-w-0 truncate">
          {allDocs ? (
            // Cross-document: where the passage came from beats where it
            // sits — "of N" would mix counts from different documents.
            <>
              <span className="text-mute">{s.filename ?? "document"}</span>
              {" · "}Passage {s.chunk_index + 1}
            </>
          ) : (
            <>
              Passage {s.chunk_index + 1} of {Math.max(numChunks, 1)}
            </>
          )}
          {s.page != null && <span className="text-mute"> · Page {s.page}</span>}
        </span>
        {s.score != null ? (
          <span className="ml-auto inline-flex items-center gap-1.5">
            {matchLabel(s.score)}
            <span className="inline-block h-1 w-[34px] overflow-hidden rounded-sm bg-sand">
              <motion.span
                initial={{ width: 0 }}
                animate={{ width: `${pct(s.score)}%` }}
                transition={{ duration: 0.5, ease: "easeOut", delay: index * 0.06 + 0.2 }}
                className={`block h-full ${active ? "bg-ink" : "bg-[#c9c2af]"}`}
              />
            </span>
          </span>
        ) : (
          <span className="ml-auto font-normal">In reading order</span>
        )}
      </div>
      {/* Animated expand/collapse: height between 2 clamped lines and auto.
          A gradient fade stands in for the ellipsis while collapsed. */}
      <motion.div
        initial={false}
        animate={{ height: active ? "auto" : COLLAPSED_PX }}
        transition={spring.gentle}
        className="relative overflow-hidden"
      >
        <div>
          <Highlighted text={s.text} spans={spans} />
        </div>
        {!active && (
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-4 bg-gradient-to-t from-white" />
        )}
      </motion.div>
    </motion.div>
  );
}

interface SourceListProps {
  current: Exchange | null;
  /** True when the answers search every document; hides the spine. */
  allDocs: boolean;
  /** Index of the selected exchange — keys the passage column so the
      stagger replays when the user switches answers. */
  selEx: number;
  numChunks: number;
  selSrc: number;
  hot: number;
  ghosts: number[];
  open: boolean;
  onClose: () => void;
  onPick: (n: number) => void;
  onHover: (n: number) => void;
}

export default function SourceList({
  current,
  allDocs,
  selEx,
  numChunks,
  selSrc,
  hot,
  ghosts,
  open,
  onClose,
  onPick,
  onHover,
}: SourceListProps) {
  const visible = current ? visibleSources(current.response) : [];
  // <lg: a slide-up bottom sheet driven by `open`. ≥lg: the lg:* variants win
  // over the conditional translate, so the panel is always visible.
  // Kept as a CSS transform transition (not motion) — an inline motion
  // transform would override the lg:static desktop layout.
  return (
    <aside
      className={`fixed inset-x-0 bottom-0 z-40 flex h-[72dvh] w-full flex-col rounded-t-2xl border-t border-line bg-panel shadow-[0_-10px_30px_rgba(70,58,35,0.18)] transition-transform duration-[350ms] ease-[cubic-bezier(0.32,0.72,0,1)] ${
        open ? "translate-y-0" : "translate-y-full"
      } lg:static lg:z-auto lg:h-auto lg:w-[420px] lg:flex-shrink-0 lg:translate-y-0 lg:rounded-none lg:border-l lg:border-t-0 lg:shadow-none lg:transition-none xl:w-[460px]`}
    >
      <div className="flex h-16 flex-shrink-0 items-center gap-2 border-b border-line px-4 lg:px-6">
        <span className="inline-block h-2 w-[18px] rounded-sm bg-hl" />
        <h3 className="text-[13px] font-bold tracking-wide">
          From your document
        </h3>
        {current && (
          <span className="ml-auto max-w-[40%] truncate text-[11.5px] text-faint lg:max-w-[45%]">
            for &ldquo;{current.question}&rdquo;
          </span>
        )}
        <button
          onClick={onClose}
          aria-label="Close sources"
          className={`-mr-1 flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full text-mute transition-colors hover:bg-sand lg:hidden ${
            current ? "" : "ml-auto"
          }`}
        >
          ✕
        </button>
      </div>

      {current && visible.length > 0 ? (
        <div className="flex flex-1 gap-3.5 overflow-y-auto overscroll-contain pb-[calc(1.5rem+env(safe-area-inset-bottom))] pl-4 pr-4 pt-6 lg:gap-[18px] lg:py-8 lg:pl-5 lg:pr-6">
          {!allDocs && (
            <Spine
              items={visible}
              ghosts={ghosts}
              numChunks={numChunks}
              activeIdx={selSrc}
              hotIdx={hot}
              onPick={onPick}
              onHover={onHover}
            />
          )}
          <div key={`ex-${selEx}`} className="flex min-w-0 flex-1 flex-col gap-[11px]">
            <AnimatePresence mode="popLayout" initial={true}>
              {visible.map(({ source, n }, index) => (
                <Passage
                  key={n}
                  s={source}
                  n={n}
                  spans={current.response.highlights[n] ?? []}
                  allDocs={allDocs}
                  index={index}
                  numChunks={numChunks}
                  active={n === selSrc}
                  hot={n === hot}
                  onClick={() => onPick(n)}
                  onHover={onHover}
                />
              ))}
            </AnimatePresence>
            <p className="mx-0.5 mt-1 text-[11.5px] leading-relaxed text-faint">
              {current.response.mode === "summary"
                ? "For summaries, these are the document's passages in reading order — not similarity matches."
                : allDocs
                  ? "These are the passages the answer cited, labeled with the document each one came from."
                  : "These are the passages the answer cited. The dots on the line show where each one sits in your document."}
              {current.response.highlights.some((spans) => spans.length > 0) &&
                " Highlighted lines are the ones the answer drew from."}
            </p>
          </div>
        </div>
      ) : (
        <div className="flex flex-1 flex-col items-center justify-center gap-3 px-12 text-center text-[13px] text-[#b9b3a4]">
          <div className="flex w-[210px] flex-col gap-[7px]">
            {[0.9, 0.65, 0.4].map((opacity, i) => (
              <div
                key={i}
                className="dc-breathe h-[38px] rounded-lg border border-dashed border-line2"
                style={
                  {
                    "--dc-breathe-base": opacity,
                    animationDelay: `${i * 0.4}s`,
                  } as React.CSSProperties
                }
              />
            ))}
          </div>
          <p className="mt-2.5 leading-relaxed">
            Every answer comes with receipts.
            <br />
            The passages it&apos;s built from will appear here.
          </p>
        </div>
      )}
    </aside>
  );
}
