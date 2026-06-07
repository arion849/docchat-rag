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

export default function ChatInterface({ documentId }: ChatInterfaceProps) {
  const [question, setQuestion] = useState("");
  const [answers, setAnswers] = useState<QueryResponse[]>([]);

  async function handleAsk() {
    // TODO:
    //   const res = await askQuestion(question, documentId);
    //   setAnswers((prev) => [...prev, res]);
    //   setQuestion("");
  }

  const disabled = !documentId || question.trim().length === 0;

  return (
    <section className="flex flex-col gap-4">
      <div className="flex flex-col gap-4">
        {answers.map((a, i) => (
          <MessageBubble key={i} response={a} />
        ))}
      </div>

      <div className="flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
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
          Ask
        </button>
      </div>
    </section>
  );
}
