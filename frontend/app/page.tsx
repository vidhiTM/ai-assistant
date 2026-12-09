
"use client";

import { useEffect, useState } from "react";

import DocumentUpload from "../components/DocumentUpload";
import ChatInterface from "../components/ChatInterface";

import {
  checkHealth,
  getDocuments,
  deleteDocument,
  type UploadedDocument
} from "../services/api";

import { Trash2 } from "lucide-react";

export default function Home() {

  const [connected, setConnected] = useState(false);
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [documentsError, setDocumentsError] = useState("");
  const [deletingDocument, setDeletingDocument] = useState<string | null>(null);

  async function fetchDocuments() {
    try {
      const response = await getDocuments();
      setDocuments(response.documents);
      setDocumentsError("");
    } catch (error) {
      console.error("Failed to fetch documents:", error);
      setDocumentsError("Unable to load documents.");
    }
  }

  async function handleDeleteDocument(filename: string) {

    const confirmed = window.confirm(
      `Are you sure you want to delete ${filename}?`
    );

    if (!confirmed) return;

    setDeletingDocument(filename);

    try {

      await deleteDocument(filename);

      await fetchDocuments();

    } catch (error) {

      console.error("Failed to delete document:", error);

      setDocumentsError("Unable to delete document.");

    } finally {

      setDeletingDocument(null);

    }
  }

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
    void fetchDocuments();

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
            onUploadSuccess={() => {
              void fetchDocuments();
            }}
          />

          <div className="mt-6">

            <h3 className="mb-3 text-sm font-semibold">
              Uploaded Documents ({documents.length})
            </h3>

            {documentsError && (
              <p className="text-xs text-red-600">
                {documentsError}
              </p>
            )}

            {!documentsError && documents.length === 0 && (
              <p className="text-xs text-gray-500">
                No documents uploaded yet.
              </p>
            )}

            {documents.map((document) => (

              <div
                key={document.filename}
                className="mb-3 rounded-lg border bg-gray-50 p-3"
              >

                <div className="flex items-start justify-between gap-2">

                  <p className="break-all text-sm font-medium">
                    {document.filename}
                  </p>

                  <button
                    type="button"
                    title="Delete document"
                    aria-label={`Delete ${document.filename}`}
                    disabled={deletingDocument !== null}
                    onClick={() => {
                      void handleDeleteDocument(document.filename);
                    }}
                    className="shrink-0 text-gray-500 hover:text-red-600 disabled:opacity-50"
                  >
                    <Trash2 size={16} />
                  </button>

                </div>

                <p className="mt-1 text-xs text-gray-500">
                  {document.total_pages} pages · {document.total_chunks} chunks
                </p>

                <p className="mt-2 text-xs font-medium text-green-600">
                  Indexed
                </p>

              </div>

            ))}

          </div>

        </aside>

        {/* Chat */}

        <ChatInterface />

      </div>

    </main>

  );
}
