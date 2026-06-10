"use client";

/**
 * MessageBubble — one exchange: the question bubble plus the answer card
 * with its "Backed by" citation pills linking into the verification panel.
 */

import type { Exchange } from "@/app/page";

interface MessageBubbleProps {
  exchange: Exchange;
  selected: boolean;
  selSrc: number;
  hot: number;
  onSelect: () => void;
  onPickSource: (n: number) => void;
  onHoverSource: (n: number) => void;
}

function Pill({
  n,
  state,
  onClick,
  onHover,
}: {
  n: number;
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
    <button
      onClick={onClick}
      onMouseEnter={() => onHover(true)}
      onMouseLeave={() => onHover(false)}
      className={`h-7 w-7 rounded-full border-[1.5px] text-xs font-bold text-ink transition-all lg:h-[22px] lg:w-[22px] lg:text-[11px] ${styles}`}
    >
      {n + 1}
    </button>
  );
}

export default function MessageBubble({
  exchange,
  selected,
  selSrc,
  hot,
  onSelect,
  onPickSource,
  onHoverSource,
}: MessageBubbleProps) {
  const { question, response } = exchange;
  return (
    <>
      <p className="dc-fade max-w-[85%] self-end rounded-2xl rounded-br-md bg-ink px-4 py-2.5 text-sm leading-normal text-paper sm:max-w-[75%]">
        {question}
      </p>
      <div
        onClick={onSelect}
        className={`dc-fade max-w-[88%] cursor-pointer self-start rounded-2xl rounded-tl-md border bg-white px-[18px] py-4 transition-all ${
          selected
            ? "border-[#c9c2af] shadow-[0_2px_10px_rgba(70,58,35,0.07)]"
            : "border-line"
        }`}
      >
        <p className="m-0 whitespace-pre-wrap text-[14.5px] leading-relaxed">
          {response.answer}
        </p>
        <div className="mt-3 flex items-center gap-2 lg:gap-[7px]">
          <span className="mr-0.5 text-[11.5px] text-mute">Backed by</span>
          {response.sources.map((_, n) => (
            <Pill
              key={n}
              n={n}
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
        </div>
      </div>
    </>
  );
}
