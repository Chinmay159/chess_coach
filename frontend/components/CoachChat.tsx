"use client";

import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { streamCoachMessage } from "@/lib/api";
import type { CoachMessage } from "@/types/coach";

const STARTER_QUESTIONS = [
  "What should I work on?",
  "What kind of player am I?",
  "What are my biggest strengths?",
];

const INITIAL_MESSAGE =
  "I'm your SecondMove Coach. Ask me about your strengths, weaknesses, play style, tactical tendencies, or what you should work on next.";

export default function CoachChat() {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<CoachMessage[]>([
    { role: "assistant", content: INITIAL_MESSAGE },
  ]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scrollContainerRef = useRef<HTMLDivElement | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const lastScrollTopRef = useRef(0);
  const shouldAutoScrollRef = useRef(true);
  const restoringScrollRef = useRef(false);

  useEffect(() => {
    if (!open) {
      return;
    }
    const container = scrollContainerRef.current;
    if (!container) {
      return;
    }

    restoringScrollRef.current = true;
    requestAnimationFrame(() => {
      container.scrollTop = lastScrollTopRef.current;
      requestAnimationFrame(() => {
        restoringScrollRef.current = false;
      });
    });
  }, [open]);

  useEffect(() => {
    if (!open || restoringScrollRef.current || !shouldAutoScrollRef.current) {
      return;
    }
    scrollRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading, open]);

  function handleScroll(event: React.UIEvent<HTMLDivElement>) {
    if (restoringScrollRef.current) {
      return;
    }
    const container = event.currentTarget;
    lastScrollTopRef.current = container.scrollTop;
    const distanceFromBottom =
      container.scrollHeight - container.scrollTop - container.clientHeight;
    shouldAutoScrollRef.current = distanceFromBottom < 80;
  }

  function closeChat() {
    const container = scrollContainerRef.current;
    if (container) {
      lastScrollTopRef.current = container.scrollTop;
    }
    setOpen(false);
  }

  async function submitMessage(nextMessage?: string) {
    const content = (nextMessage ?? input).trim();
    if (!content || loading) {
      return;
    }

    const nextMessages: CoachMessage[] = [
      ...messages,
      { role: "user", content },
      { role: "assistant", content: "" },
    ];
    const assistantIndex = nextMessages.length - 1;
    shouldAutoScrollRef.current = true;
    setMessages(nextMessages);
    setInput("");
    setError(null);
    setLoading(true);

    try {
      await streamCoachMessage(content, messages.slice(-10), (chunk) => {
        setMessages((current) =>
          current.map((message, index) =>
            index === assistantIndex
              ? { ...message, content: `${message.content}${chunk}` }
              : message,
          ),
        );
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : "The AI Coach could not respond.";
      setError(message);
      setMessages((current) =>
        current.map((item, index) =>
          index === assistantIndex
            ? {
                role: "assistant",
                content: "I could not answer that just now. Please try again in a moment.",
              }
            : item,
        ),
      );
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitMessage();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submitMessage();
    }
  }

  return (
    <div className="fixed bottom-20 right-4 z-[70] sm:bottom-6 sm:right-6">
      {open && (
        <section
          aria-label="SecondMove AI Coach"
          className="mb-3 flex h-[min(640px,calc(100vh-7rem))] w-[calc(100vw-2rem)] max-w-[420px] flex-col overflow-hidden rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] shadow-2xl shadow-emerald-950/20 sm:w-[420px]"
        >
          <header className="flex items-center justify-between border-b border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-4 py-3">
            <div className="flex items-center gap-3">
              <span className="material-symbols-outlined flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--primary)] text-[var(--on-primary)]">
                psychology
              </span>
              <div>
                <h2 className="font-display text-base font-bold text-[var(--on-surface)]">
                  SecondMove Coach
                </h2>
                <p className="text-xs font-semibold text-[var(--on-surface-variant)]">
                  Personalized chess guidance
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={closeChat}
              className="rounded-full p-2 text-[var(--on-surface-variant)] transition hover:bg-[var(--surface-container-high)] hover:text-[var(--primary)]"
              aria-label="Close coach"
              title="Close"
            >
              <span className="material-symbols-outlined text-xl">close</span>
            </button>
          </header>

          <div
            ref={scrollContainerRef}
            onScroll={handleScroll}
            className="flex-1 space-y-3 overflow-y-auto px-4 py-4"
          >
            {messages.map((message, index) => (
              <div
                key={`${message.role}-${index}`}
                className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[86%] rounded-xl px-3 py-2 text-sm leading-6 ${
                    message.role === "user"
                      ? "bg-[var(--primary)] text-[var(--on-primary)]"
                      : "bg-[var(--surface-container)] text-[var(--on-surface)]"
                  }`}
                >
                  {message.role === "assistant" ? (
                    message.content ? (
                      <MarkdownContent content={message.content} />
                    ) : (
                      <span className="inline-flex items-center gap-2 font-semibold text-[var(--on-surface-variant)]">
                        <span className="h-2 w-2 animate-pulse rounded-full bg-[var(--primary)]" />
                        Thinking
                      </span>
                    )
                  ) : (
                    message.content
                  )}
                </div>
              </div>
            ))}

            {messages.length === 1 && (
              <div className="flex flex-wrap gap-2 pt-1">
                {STARTER_QUESTIONS.map((question) => (
                  <button
                    key={question}
                    type="button"
                    onClick={() => void submitMessage(question)}
                    className="rounded-full border border-[var(--outline-variant)] px-3 py-1.5 text-xs font-bold text-[var(--on-surface-variant)] transition hover:bg-[var(--secondary-container)] hover:text-[var(--primary)]"
                  >
                    {question}
                  </button>
                ))}
              </div>
            )}

            {error && (
              <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-700 dark:border-red-900/60 dark:bg-red-950/30 dark:text-red-200">
                {error}
              </p>
            )}
            <div ref={scrollRef} />
          </div>

          <form onSubmit={handleSubmit} className="border-t border-[var(--outline-variant)] p-3">
            <div className="flex items-end gap-2 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] p-2">
              <textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={handleKeyDown}
                rows={1}
                maxLength={2000}
                placeholder="Ask your coach..."
                className="max-h-28 min-h-10 flex-1 resize-none border-0 bg-transparent px-2 py-2 text-sm text-[var(--on-surface)] outline-none placeholder:text-[var(--on-surface-variant)] focus:ring-0"
                disabled={loading}
              />
              <button
                type="submit"
                disabled={!input.trim() || loading}
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[var(--primary)] text-[var(--on-primary)] transition hover:bg-[var(--primary-container)] disabled:cursor-not-allowed disabled:opacity-50"
                aria-label="Send message"
                title="Send"
              >
                <span className="material-symbols-outlined text-xl">send</span>
              </button>
            </div>
          </form>
        </section>
      )}

      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="flex h-14 w-14 items-center justify-center rounded-full bg-[var(--primary)] text-[var(--on-primary)] shadow-xl shadow-emerald-950/25 transition hover:bg-[var(--primary-container)]"
          aria-label="Open SecondMove Coach"
          title="SecondMove Coach"
        >
          <span className="material-symbols-outlined">psychology</span>
        </button>
      )}
    </div>
  );
}

function MarkdownContent({ content }: { content: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
        strong: ({ children }) => <strong className="font-bold">{children}</strong>,
        ul: ({ children }) => <ul className="mb-2 list-disc space-y-1 pl-5 last:mb-0">{children}</ul>,
        ol: ({ children }) => <ol className="mb-2 list-decimal space-y-1 pl-5 last:mb-0">{children}</ol>,
        li: ({ children }) => <li>{children}</li>,
        code: ({ children }) => (
          <code className="rounded bg-black/10 px-1 py-0.5 font-mono text-[0.85em] dark:bg-white/10">
            {children}
          </code>
        ),
        a: ({ children, href }) => (
          <a
            href={href}
            target="_blank"
            rel="noreferrer"
            className="font-semibold text-[var(--primary)] underline underline-offset-2"
          >
            {children}
          </a>
        ),
      }}
    >
      {content}
    </ReactMarkdown>
  );
}
