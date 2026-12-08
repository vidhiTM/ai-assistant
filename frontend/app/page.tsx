
"use client";

import { useEffect, useState } from "react";

import DocumentUpload from "../components/DocumentUpload";
import ChatInterface from "../components/ChatInterface";

import { checkHealth } from "../services/api";

export default function Home() {

  const [connected, setConnected] = useState(false);

  useEffect(() => {

    async function connectBackend() {

      try {

        const response = await checkHealth();

        setConnected(response.status === "healthy");

      } catch {

        setConnected(false);

      }
    }

    void connectBackend();

  }, []);

  return (

    <main className="min-h-screen bg-gray-50 text-gray-900">

      {/* Header */}

      <header className="flex items-center justify-between border-b bg-white px-6 py-4">

        <h1 className="text-lg font-semibold">
          AI Document Assistant
        </h1>

        <div className="flex items-center gap-2 text-xs">

          <span
            className={`h-2 w-2 rounded-full ${
              connected ? "bg-green-500" : "bg-red-500"
            }`}
          />

          {connected ? "Connected" : "Disconnected"}

        </div>

      </header>

      {/* Main layout */}

      <div className="grid gap-4 p-4 md:grid-cols-[280px_minmax(0,1fr)]">

        {/* Document upload */}

        <aside className="rounded-xl border bg-white p-4">

          <h2 className="mb-4 text-sm font-semibold">
            Documents
          </h2>

          <DocumentUpload
            onUploadSuccess={() => {}}
          />

        </aside>

        {/* Chat */}

        <ChatInterface />

      </div>

    </main>

  );
}
