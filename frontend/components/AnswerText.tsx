"use client";

/**
 * AnswerText — renders an answer's light Markdown (bold, lists) and turns
 * its citations into clickable pills that jump to the cited passage.
 */

import { useMemo } from "react";
import Markdown, { type Components } from "react-markdown";

// "[Source 2]", "[Sources 1 and 3]" — same forms the backend parses.
const CITATION = /\[\s*sources?\b([^\]]*)\]/gi;
const CITE_HREF = /^#cite-(\d+)$/;

/** Rewrite citations as Markdown links that the `a` renderer makes pills. */
function linkCitations(answer: string, numSources: number): string {
  return answer.replace(CITATION, (whole, body: string) => {
    const numbers = (body.match(/\d+/g) ?? [])
      .map(Number)
      .filter((n) => n >= 1 && n <= numSources);
    if (!numbers.length) return whole; // leave stray refs as plain text
    return numbers.map((n) => `[${n}](#cite-${n})`).join(" ");
  });
}

interface AnswerTextProps {
  answer: string;
  numSources: number;
  onCite: (n: number) => void;
  onHover: (n: number) => void;
}

export default function AnswerText({
  answer,
  numSources,
  onCite,
  onHover,
}: AnswerTextProps) {
  const components: Components = {
    a({ href, children }) {
      const cite = href?.match(CITE_HREF);
      // Answers can quote an uploaded file, so never render its links.
      if (!cite) return <>{children}</>;
      const n = Number(cite[1]) - 1;
      return (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onCite(n);
          }}
          onMouseEnter={() => onHover(n)}
          onMouseLeave={() => onHover(-1)}
          title={`Show passage ${n + 1}`}
          aria-label={`Show passage ${n + 1}`}
          className="mx-px inline-flex h-[17px] w-[17px] -translate-y-px items-center justify-center rounded-full border-[1.5px] border-tick bg-[#faf7f1] align-middle text-[10px] font-bold leading-none text-ink transition-all hover:scale-110 hover:border-ink hover:bg-hl"
        >
          {n + 1}
        </button>
      );
    },
  };

  const markdown = useMemo(
    () => linkCitations(answer, numSources),
    [answer, numSources],
  );

  return (
    <Markdown components={components} disallowedElements={["img"]}>
      {markdown}
    </Markdown>
  );
}
