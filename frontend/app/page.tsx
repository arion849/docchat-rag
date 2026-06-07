"use client";

/**
 * DocChat home page.
 *
 * Composition (stub): the upload area sets the active document, then the
 * chat interface queries against it. Wire real state + API calls in
 * Claude Code; the component contracts are defined in ./components.
 */

import { useState } from "react";
import ChatInterface from "@/components/ChatInterface";
import UploadArea from "@/components/UploadArea";

export default function Home() {
  const [documentId, setDocumentId] = useState<string | null>(null);

  return (
    <main className="mx-auto flex max-w-2xl flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-2xl font-semibold">DocChat</h1>
        <p className="text-sm text-gray-500">
          Upload a PDF or TXT file and ask it questions.
        </p>
      </header>

      <UploadArea onUploaded={setDocumentId} />
      <ChatInterface documentId={documentId} />
    </main>
  );
}
