"use client";

/** Collapsible list of the source chunks used to ground an answer. */

import { type SourceChunk } from "@/lib/api";

export default function SourceList({ sources }: { sources: SourceChunk[] }) {
  if (!sources?.length) return null;

  return (
    <details className="mt-3">
      <summary className="cursor-pointer text-xs font-medium text-gray-600">
        Sources ({sources.length})
      </summary>
      <ul className="mt-2 flex flex-col gap-2">
        {sources.map((s, i) => (
          <li
            key={i}
            className="rounded border border-gray-100 bg-gray-50 p-2 text-xs text-gray-700"
          >
            <span className="text-gray-400">#{s.chunk_index} · {s.score.toFixed(3)}</span>
            <p className="mt-1 whitespace-pre-wrap">{s.text}</p>
          </li>
        ))}
      </ul>
    </details>
  );
}
