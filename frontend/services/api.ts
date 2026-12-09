import axios from "axios";

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000",

  timeout: 120000,
});

// Source interface

export interface Source {
  filename: string;
  page_number: number;
  chunk_id: number;
  distance: number;
}

// Chat response interface

export interface ChatResponse {
  question: string;
  answer: string;
  sources: Source[];
}

// Upload response interface

export interface UploadResponse {
  message: string;
  filename: string;
  total_pages: number;
  total_chunks: number;
  stored_chunks: number;
}

// Statistics interface

export interface StatsResponse {
  total_stored_chunks: number;
}

// Health check API

export async function checkHealth() {
  const response = await api.get<{ status: string }>("/health");

  return response.data;
}

// PDF upload API

export async function uploadPDF(file: File): Promise<UploadResponse> {
  const formData = new FormData();

  formData.append("file", file);

  const response = await api.post<UploadResponse>("/upload", formData, {
    timeout: 300000,
  });

  return response.data;
}

// Chat API

export async function sendMessage(
  question: string,
  top_k: number = 3,
): Promise<ChatResponse> {
  const response = await api.post<ChatResponse>(
    "/chat",
    {
      question,
      top_k,
    },
    {
      timeout: 300000,
    },
  );

  return response.data;
}

// Database statistics API

export async function getStats(): Promise<StatsResponse> {
  const response = await api.get<StatsResponse>("/stats");

  return response.data;
}

export interface UploadedDocument {
  filename: string;
  total_chunks: number;
  total_pages: number;
}

export interface DocumentsResponse {
  documents: UploadedDocument[];
}

export async function getDocuments(): Promise<DocumentsResponse> {
  const response = await api.get<DocumentsResponse>("/documents");
  return response.data;
}

export async function deleteDocument(filename: string) {
  const response = await api.delete("/documents", {
    params: { filename }
  });

  return response.data;
}