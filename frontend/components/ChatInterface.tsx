"use client";

/**
 * ChatInterface — question input + scrollable list of answers.
 * Each answer renders its source chunks via <SourceList />.
 */

import { useState } from "react";
import { askQuestion, type QueryResponse } from "@/lib/api";
import MessageBubble from "@/components/MessageBubble";

interface ChatInterfaceProps {
  documentId: string | null;
}

interface Exchange {
  question: string;
  response: QueryResponse;
}

export default function ChatInterface({ documentId }: ChatInterfaceProps) {
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>("");

  async function handleAsk() {
    const asked = question.trim();
    if (!asked || loading) return;
    setLoading(true);
    setError("");
    try {
      const res = await askQuestion(asked, documentId);
      setExchanges((prev) => [...prev, { question: asked, response: res }]);
      setQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Query failed.");
    } finally {
      setLoading(false);
    }
  }

  const disabled = !documentId || question.trim().length === 0 || loading;

  return (
    <section className="flex flex-col gap-4">
      <div className="flex flex-col gap-4">
        {exchanges.map((exchange, i) => (
          <div key={i} className="flex flex-col gap-2">
            <p className="self-end rounded-lg bg-gray-900 px-3 py-2 text-sm text-white">
              {exchange.question}
            </p>
            <MessageBubble response={exchange.response} />
          </div>
        ))}
        {loading && (
          <p className="text-xs text-gray-400">Thinking&hellip;</p>
        )}
        {error && <p className="text-xs text-red-600">{error}</p>}
      </div>

      <div className="flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !disabled) void handleAsk();
          }}
          placeholder={
            documentId ? "Ask a question..." : "Upload a document first"
          }
          className="flex-1 rounded-md border border-gray-300 px-3 py-2 text-sm"
        />
        <button
          onClick={() => void handleAsk()}
          disabled={disabled}
          className="rounded-md bg-gray-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-40"
        >
          {loading ? "Asking..." : "Ask"}
        </button>
      </div>
    </section>
  );
}
