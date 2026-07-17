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
      className="rounded-2xl border border-emerald-800/15 bg-white/85 p-6 shadow-lg shadow-emerald-950/10"
    >
      <fieldset className="border-0 p-0">
        <legend className="block text-sm font-semibold text-stone-800">
          Which color did you play?
        </legend>
        <p className="mt-1 text-sm text-stone-600">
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
                    ? "border-emerald-700 bg-emerald-100 text-emerald-900"
                    : "border-stone-300 bg-white text-stone-700 hover:border-emerald-500 hover:bg-emerald-50"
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
        className="mt-6 block text-sm font-semibold text-stone-800"
      >
        Upload a PGN file
      </label>
      <p className="mt-1 text-sm text-stone-600">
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
          className="block w-full text-sm text-stone-700 file:mr-4 file:rounded-lg file:border-0 file:bg-emerald-700 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-white hover:file:bg-emerald-600 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={disabled || !selectedFile}
          className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white shadow-md shadow-emerald-900/15 transition hover:bg-emerald-600 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Analyze game
        </button>
      </div>

      {/* {fileName && (
        <p className="mt-3 text-xs text-stone-500">Selected: {fileName}</p>
      )} */}
    </form>
  );
}
