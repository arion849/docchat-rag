"use client";

/** Renders a single answer plus its source chunks. */

import { type QueryResponse } from "@/lib/api";
import SourceList from "@/components/SourceList";

export default function MessageBubble({
  response,
}: {
  response: QueryResponse;
}) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-4">
      <p className="whitespace-pre-wrap text-sm text-gray-900">
        {response.answer}
      </p>
      <p className="mt-2 text-[11px] uppercase tracking-wide text-gray-400">
        {response.model}
      </p>
      <SourceList sources={response.sources} />
    </div>
  );
}
