"use client";

import { useRef, useState } from "react";
import axios from "axios";

import {
  UploadCloud,
  FileText,
  Loader2,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";

import { uploadPDF, type UploadResponse } from "../services/api";

interface DocumentUploadProps {
  onUploadSuccess: (document: UploadResponse) => void;
}

export default function DocumentUpload({
  onUploadSuccess,
}: DocumentUploadProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [uploading, setUploading] = useState(false);

  const [error, setError] = useState("");

  const [document, setDocument] = useState<UploadResponse | null>(null);

  async function handleFileUpload(file: File) {
    if (uploading) return;

    setError("");
    setDocument(null);

    // Validate PDF extension

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files are allowed.");
      return;
    }

    // Validate file size

    if (file.size > 10 * 1024 * 1024) {
      setError("File size must not exceed 10 MB.");
      return;
    }

    setUploading(true);

    try {
      // Call backend upload API

      const response = await uploadPDF(file);

      setDocument(response);

      onUploadSuccess(response);
    } catch (error) {
      console.error("PDF Upload Error:", error);

      if (axios.isAxiosError(error)) {
        console.error("Error Code:", error.code);
        console.error("Error Message:", error.message);
        console.error("Response Status:", error.response?.status);
        console.error("Response Data:", error.response?.data);

        const detail = error.response?.data?.detail;

        if (typeof detail === "string") {
          setError(detail);
        } else if (
          error.code === "ECONNABORTED" ||
          error.code === "ETIMEDOUT"
        ) {
          setError(
            "Upload timed out. The backend may still be processing the PDF.",
          );
        } else {
          setError(
            `${error.response?.status ?? "Network Error"}: ${error.message}`,
          );
        }
      } else {
        setError(
          error instanceof Error ? error.message : "Something went wrong.",
        );
      }
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="space-y-4">
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,application/pdf"
        className="hidden"
        disabled={uploading}
        onChange={(event) => {
          const file = event.target.files?.[0];

          if (file) {
            void handleFileUpload(file);
          }

          event.target.value = "";
        }}
      />

      <div className="rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-6 text-center">
        {uploading ? (
          <Loader2
            size={36}
            className="mx-auto mb-3 animate-spin text-blue-600"
          />
        ) : (
          <UploadCloud size={36} className="mx-auto mb-3 text-blue-600" />
        )}

        <h3 className="font-semibold text-slate-800">
          {uploading ? "Processing document..." : "Upload a PDF"}
        </h3>

        <p className="mt-2 text-sm text-slate-500">
          {uploading
            ? "Extracting text and generating embeddings"
            : "PDF files only. Maximum size 10 MB."}
        </p>

        <button
          type="button"
          disabled={uploading}
          onClick={() => fileInputRef.current?.click()}
          className="mt-4 w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {uploading ? "Indexing..." : "Choose PDF"}
        </button>
      </div>

      {/* Error message */}

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"
        >
          <AlertCircle size={18} className="shrink-0" />

          <span>{error}</span>
        </div>
      )}

      {/* Upload success */}

      {document && (
        <div className="rounded-xl border border-green-200 bg-green-50 p-4">
          <div className="flex items-center gap-2 text-sm font-medium text-green-700">
            <CheckCircle2 size={18} />
            Indexed successfully
          </div>

          <div className="mt-3 flex items-start gap-2">
            <FileText size={20} className="shrink-0 text-slate-600" />

            <div className="min-w-0">
              <p className="break-all text-sm font-medium text-slate-800">
                {document.filename}
              </p>

              <p className="mt-1 text-xs text-slate-500">
                {document.total_pages} pages
                {" · "}
                {document.total_chunks} chunks
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
