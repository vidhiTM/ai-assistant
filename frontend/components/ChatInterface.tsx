
"use client";

import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import axios from "axios";
import ReactMarkdown from "react-markdown";

import {
  Send,
  Loader2,
  Trash2,
  FileText,
} from "lucide-react";

import {
  sendMessage,
  type Source,
} from "../services/api";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
}

export default function ChatInterface() {

  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const chatRef = useRef<HTMLDivElement>(null);

  useEffect(() => {

    if (chatRef.current) {

      chatRef.current.scrollTop =
        chatRef.current.scrollHeight;

    }

  }, [messages, loading]);

  async function handleSend(
    event: FormEvent<HTMLFormElement>
  ) {

    event.preventDefault();

    const text = question.trim();

    if (!text || loading) return;

    setError("");
    setLoading(true);
    setQuestion("");

    const userMessage: Message = {
      id: crypto.randomUUID(),
      role: "user",
      content: text,
    };

    setMessages((previous) => [
      ...previous,
      userMessage,
    ]);

    try {

      const response = await sendMessage(text, 3);

      const assistantMessage: Message = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: response.answer,
        sources: response.sources,
      };

      setMessages((previous) => [
        ...previous,
        assistantMessage,
      ]);

    } catch (error) {

      if (axios.isAxiosError(error)) {

        const detail = error.response?.data?.detail;

        setError(
          typeof detail === "string"
            ? detail
            : error.message
        );

      } else {

        setError("Unable to generate an answer.");

      }

      setMessages((previous) =>
        previous.filter(
          (message) => message.id !== userMessage.id
        )
      );

      setQuestion(text);

    } finally {

      setLoading(false);

    }
  }

  function clearChat() {

    setMessages([]);
    setQuestion("");
    setError("");

  }

  return (

    <section className="flex h-[calc(100dvh-100px)] min-h-[450px] flex-col overflow-hidden rounded-xl border bg-white">

      {/* Chat header */}

      <div className="flex items-center justify-between border-b px-5 py-3">

        <h2 className="font-medium">Chat</h2>

        <button
          type="button"
          onClick={clearChat}
          disabled={loading || messages.length === 0}
          title="Clear chat"
          aria-label="Clear chat"
          className="rounded p-2 text-gray-500 hover:bg-gray-100 disabled:opacity-40"
        >
          <Trash2 size={18} />
        </button>

      </div>

      {/* Messages */}

      <div
        ref={chatRef}
        className="flex-1 space-y-5 overflow-y-auto p-5"
      >

        {messages.length === 0 && (

          <div className="flex h-full items-center justify-center">

            <p className="text-sm text-gray-400">
              Upload a PDF and ask a question.
            </p>

          </div>

        )}

        {messages.map((message) => (

          <div
            key={message.id}
            className={`flex ${
              message.role === "user"
                ? "justify-end"
                : "justify-start"
            }`}
          >

            <div
              className={`max-w-[85%] min-w-0 break-words rounded-xl px-4 py-3 text-sm ${
                message.role === "user"
                  ? "bg-blue-600 text-white"
                  : "bg-gray-100 text-gray-800"
              }`}
            >

              {message.role === "assistant" ? (

                <div className="space-y-2 leading-relaxed [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_pre]:overflow-x-auto">

                  <ReactMarkdown>
                    {message.content}
                  </ReactMarkdown>

                </div>

              ) : (

                <p>{message.content}</p>

              )}

              {/* Retrieved sources */}

              {message.sources &&
                message.sources.length > 0 && (

                <div className="mt-3 border-t border-gray-300 pt-3">

                  <p className="mb-2 text-xs font-medium text-gray-500">
                    Retrieved Sources
                  </p>

                  {message.sources.map((source, index) => (

                    <div
                      key={index}
                      className="mb-1 flex items-center gap-2 text-xs text-gray-600"
                    >

                      <FileText
                        size={14}
                        className="shrink-0"
                      />

                      <span className="break-all">
                        {source.filename} — Page {source.page_number}
                      </span>

                    </div>

                  ))}

                </div>

              )}

            </div>

          </div>

        ))}

        {loading && (

          <div className="flex items-center gap-2 text-sm text-gray-500">

            <Loader2
              size={16}
              className="animate-spin"
            />

            Generating answer...

          </div>

        )}

      </div>

      {/* Error */}

      {error && (

        <p
          role="alert"
          className="mx-4 mb-3 rounded bg-red-50 p-3 text-sm text-red-600"
        >
          {error}
        </p>

      )}

      {/* Input */}

      <form
        onSubmit={handleSend}
        className="flex gap-2 border-t p-4"
      >

        <input
          value={question}
          onChange={(event) =>
            setQuestion(event.target.value)
          }
          placeholder="Ask a question..."
          aria-label="Your question"
          disabled={loading}
          className="min-w-0 flex-1 rounded-lg border px-4 py-3 text-sm outline-none focus:border-blue-500"
        />

        <button
          type="submit"
          disabled={loading || !question.trim()}
          aria-label="Send question"
          className="rounded-lg bg-blue-600 px-4 text-white hover:bg-blue-700 disabled:opacity-40"
        >

          {loading ? (

            <Loader2
              size={18}
              className="animate-spin"
            />

          ) : (

            <Send size={18} />

          )}

        </button>

      </form>

    </section>

  );
}
