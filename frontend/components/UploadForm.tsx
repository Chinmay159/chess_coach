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
  const [playerColor, setPlayerColor] = useState<PlayerColor>("white");

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setFileName(file?.name ?? null);
  }

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (selectedFile) {
      onAnalyze(selectedFile, playerColor);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-slate-700/60 bg-slate-900/40 p-6 shadow-lg"
    >
      <fieldset className="border-0 p-0">
        <legend className="block text-sm font-medium text-slate-200">
          Which color did you play?
        </legend>
        <p className="mt-1 text-sm text-slate-400">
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
                    ? "border-emerald-500 bg-emerald-500/15 text-emerald-100"
                    : "border-slate-600 bg-slate-800/50 text-slate-300 hover:border-slate-500"
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>
      </fieldset>

      <label
        htmlFor="pgn-upload"
        className="mt-6 block text-sm font-medium text-slate-200"
      >
        Upload a PGN file
      </label>
      <p className="mt-1 text-sm text-slate-400">
        Export a game from Chess.com or Lichess as PGN, then upload it here.
      </p>

      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <input
          ref={inputRef}
          id="pgn-upload"
          type="file"
          accept=".pgn,text/plain"
          onChange={handleFileChange}
          disabled={disabled}
          className="block w-full text-sm text-slate-300 file:mr-4 file:rounded-lg file:border-0 file:bg-slate-700 file:px-4 file:py-2 file:text-sm file:font-medium file:text-slate-100 hover:file:bg-slate-600 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={disabled || !selectedFile}
          className="rounded-lg bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Analyze game
        </button>
      </div>

      {fileName && (
        <p className="mt-3 text-xs text-slate-500">Selected: {fileName}</p>
      )}
    </form>
  );
}
