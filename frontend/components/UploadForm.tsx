"use client";

import { useRef, useState } from "react";

import type { PlayerColor } from "@/types/analysis";

interface UploadFormProps {
  onAnalyze: (file: File, playerColor: PlayerColor) => void;
  disabled?: boolean;
}

const COLOR_OPTIONS: { value: PlayerColor; label: string }[] = [
  { value: "white", label: "White" },
  { value: "black", label: "Black" },
];

export default function UploadForm({ onAnalyze, disabled }: UploadFormProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [pgnText, setPgnText] = useState("");
  const [playerColor, setPlayerColor] = useState<PlayerColor>("white");
  const hasPgnText = pgnText.trim().length > 0;
  const canAnalyze = hasPgnText || selectedFile !== null;

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setFileName(file?.name ?? null);
    if (file) {
      setPgnText("");
    }
  }

  function handlePgnTextChange(event: React.ChangeEvent<HTMLTextAreaElement>) {
    const nextText = event.target.value;
    setPgnText(nextText);
    if (nextText.length > 0 && selectedFile) {
      setSelectedFile(null);
      setFileName(null);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
  }

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();

    if (hasPgnText) {
      const pastedPgn = new File([pgnText.trim()], "pasted-game.pgn", {
        type: "text/plain",
      });
      onAnalyze(pastedPgn, playerColor);
      return;
    }

    if (selectedFile) {
      onAnalyze(selectedFile, playerColor);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="premium-panel rounded-2xl p-6"
    >
      <fieldset className="border-0 p-0">
        <legend className="block text-sm font-semibold text-[var(--on-surface)]">
          Which color did you play?
        </legend>
        <p className="mt-1 text-sm text-[var(--on-surface-variant)]">
          We only report mistakes for the side you choose.
        </p>
        <div className="mt-3 flex gap-2" role="group" aria-label="Player color">
          {COLOR_OPTIONS.map(({ value, label }) => {
            const selected = playerColor === value;
            return (
              <button
                key={value}
                type="button"
                disabled={disabled}
                onClick={() => setPlayerColor(value)}
                className={`flex-1 rounded-lg border px-4 py-2.5 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-40 ${
                  selected
                    ? "border-[var(--primary)] bg-[var(--secondary-container)] text-[var(--primary)]"
                    : "border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface-variant)] hover:border-[var(--primary)] hover:text-[var(--primary)]"
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>
      </fieldset>

      <label
        htmlFor="pgn-text"
        className="mt-6 block text-sm font-semibold text-[var(--on-surface)]"
      >
        Paste PGN
      </label>
      <p className="mt-1 text-sm text-[var(--on-surface-variant)]">
        Paste a Chess.com or Lichess PGN here for the fastest analysis.
      </p>

      <textarea
        id="pgn-text"
        value={pgnText}
        onChange={handlePgnTextChange}
        disabled={disabled}
        rows={10}
        placeholder={`[Event "Live Chess"]\n[Site "Chess.com"]\n1. e4 e5 2. Nf3 Nc6`}
        className="mt-4 min-h-56 w-full resize-y rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 py-3 font-mono text-sm leading-6 text-[var(--on-surface)] shadow-inner shadow-emerald-950/5 outline-none transition placeholder:text-[var(--on-surface-variant)] focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--secondary-container)] disabled:cursor-not-allowed disabled:opacity-50"
      />

      <div className="mt-5 border-t border-[var(--outline-variant)] pt-5">
        <label
          htmlFor="pgn-upload"
          className="block text-sm font-semibold text-[var(--on-surface)]"
        >
          Or upload a PGN file
        </label>
        <p className="mt-1 text-sm text-[var(--on-surface-variant)]">
          File upload is still available if you already exported the game.
        </p>

        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={disabled}
            className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-5 py-3 text-sm font-bold text-[var(--on-surface)] transition hover:border-[var(--primary)] hover:text-[var(--primary)] disabled:cursor-not-allowed disabled:opacity-40"
          >
            <span className="material-symbols-outlined text-xl">upload_file</span>
            Choose file
          </button>
          <button
            type="submit"
            disabled={disabled || !canAnalyze}
            className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-[var(--primary)] px-5 py-3 text-sm font-bold text-[var(--on-primary)] shadow-md shadow-emerald-900/15 transition hover:bg-[var(--primary-container)] disabled:cursor-not-allowed disabled:opacity-40"
          >
            <span className="material-symbols-outlined text-xl">analytics</span>
            Analyze game
          </button>
        </div>

        <input
          ref={inputRef}
          id="pgn-upload"
          type="file"
          accept=".pgn,text/plain"
          onChange={handleFileChange}
          disabled={disabled}
          className="sr-only"
        />

        {fileName && (
          <p className="mt-3 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container)] px-3 py-2 text-xs font-medium text-[var(--on-surface-variant)]">
            Selected file: {fileName}
          </p>
        )}
      </div>
    </form>
  );
}
