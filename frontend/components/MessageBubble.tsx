"use client";

/**
 * MessageBubble — one exchange: the question bubble plus the answer card
 * with its "Backed by" citation pills linking into the verification panel.
 * "[Source N]" mentions inside the answer text become clickable inline pills
 * that jump to the same passage. Once the answer is complete, only the
 * sources it actually cited are shown (all of them if it cited none).
 */

import { motion } from "motion/react";
import type { Exchange } from "@/app/page";
import { visibleSources } from "@/lib/api";
import { answerIn, popIn, spring } from "@/lib/motion";

const CITATION = /\[Source (\d+)\]/g;

/** Answer text with "[Source N]" mentions replaced by clickable pills. */
function AnswerText({
  answer,
  numSources,
  onCite,
  onHover,
}: {
  answer: string;
  numSources: number;
  onCite: (n: number) => void;
  onHover: (n: number) => void;
}) {
  const nodes: React.ReactNode[] = [];
  let last = 0;
  for (const match of answer.matchAll(CITATION)) {
    const n = parseInt(match[1], 10) - 1;
    if (n < 0 || n >= numSources) continue; // leave stray refs as plain text
    if (match.index > last) nodes.push(answer.slice(last, match.index));
    nodes.push(
      <button
        key={`${match.index}-${n}`}
        onClick={(e) => {
          e.stopPropagation();
          onCite(n);
        }}
        onMouseEnter={() => onHover(n)}
        onMouseLeave={() => onHover(-1)}
        title={`Show passage ${n + 1}`}
        className="dc-pop mx-px inline-flex h-[17px] w-[17px] -translate-y-px items-center justify-center rounded-full border-[1.5px] border-tick bg-[#faf7f1] align-middle text-[10px] font-bold leading-none text-ink transition-all hover:scale-110 hover:border-ink hover:bg-hl"
      >
        {n + 1}
      </button>,
    );
    last = match.index + match[0].length;
  }
  nodes.push(answer.slice(last));
  return <>{nodes}</>;
}

interface MessageBubbleProps {
  exchange: Exchange;
  /** True while this exchange's answer is still arriving over SSE. */
  streaming: boolean;
  selected: boolean;
  selSrc: number;
  hot: number;
  onSelect: () => void;
  onPickSource: (n: number) => void;
  onHoverSource: (n: number) => void;
}

function Pill({
  n,
  index,
  state,
  onClick,
  onHover,
}: {
  n: number;
  /** Position in the visible row — drives the staggered pop-in. */
  index: number;
  state: "active" | "hot" | "idle";
  onClick: (e: React.MouseEvent) => void;
  onHover: (hovering: boolean) => void;
}) {
  const styles =
    state === "active"
      ? "border-ink bg-hl"
      : state === "hot"
        ? "border-[#bdb5a0] bg-[#f3eee1]"
        : "border-tick bg-[#faf7f1]";
  return (
    <motion.button
      initial={popIn.initial}
      animate={popIn.animate}
      transition={{ ...spring.pop, delay: index * 0.05 }}
      whileHover={{ scale: 1.15 }}
      whileTap={{ scale: 0.9 }}
      onClick={onClick}
      onMouseEnter={() => onHover(true)}
      onMouseLeave={() => onHover(false)}
      className={`h-7 w-7 rounded-full border-[1.5px] text-xs font-bold text-ink transition-colors lg:h-[22px] lg:w-[22px] lg:text-[11px] ${styles}`}
    >
      {n + 1}
    </motion.button>
  );
}

export default function MessageBubble({
  exchange,
  streaming,
  selected,
  selSrc,
  hot,
  onSelect,
  onPickSource,
  onHoverSource,
}: MessageBubbleProps) {
  const { question, response } = exchange;
  const visible = visibleSources(response);
  return (
    <>
      {/* No entrance: the pending bubble in ChatInterface already animated
          in with the same text — replaying it here would double-pop. */}
      <p className="max-w-[85%] self-end rounded-2xl rounded-br-md bg-ink px-4 py-2.5 text-sm leading-normal text-paper sm:max-w-[75%]">
        {question}
      </p>
      <motion.div
        initial={answerIn.initial}
        animate={answerIn.animate}
        transition={spring.gentle}
        onClick={onSelect}
        className={`max-w-[88%] cursor-pointer self-start rounded-2xl rounded-tl-md border bg-white px-[18px] py-4 transition-[border-color,box-shadow] ${
          selected
            ? "border-[#c9c2af] shadow-[0_2px_10px_rgba(70,58,35,0.07)]"
            : "border-line"
        }`}
      >
        <p className="m-0 whitespace-pre-wrap text-[14.5px] leading-relaxed">
          <AnswerText
            answer={response.answer}
            numSources={response.sources.length}
            onCite={onPickSource}
            onHover={onHoverSource}
          />
          {streaming && <span aria-hidden className="dc-caret" />}
        </p>
        <div className="mt-3 flex min-h-7 items-center gap-2 lg:min-h-[22px] lg:gap-[7px]">
          {!streaming && (
            <>
              <span className="dc-fade mr-0.5 text-[11.5px] text-mute">
                {response.mode === "summary" ? "Summary of" : "Backed by"}
              </span>
              {visible.map(({ n }, index) => (
                <Pill
                  key={n}
                  n={n}
                  index={index}
                  state={
                    selected && selSrc === n
                      ? "active"
                      : selected && hot === n
                        ? "hot"
                        : "idle"
                  }
                  onClick={(e) => {
                    e.stopPropagation();
                    onPickSource(n);
                  }}
                  onHover={(h) => onHoverSource(h ? n : -1)}
                />
              ))}
              <span className="ml-auto text-[10.5px] uppercase tracking-wide text-[#c2bcab]">
                {selected ? response.model : "click to review"}
              </span>
            </>
          )}
        </div>
      </motion.div>
    </>
  );
}
