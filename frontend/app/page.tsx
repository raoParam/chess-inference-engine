"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { analyzeGame, analyzeMove } from "../lib/api";

const SAMPLE_PGNS = {
  qh5_blunder: `[Event "Demonstration Game"]
[Site "Local"]
[Date "2026.01.01"]
[White "White Player"]
[Black "Black Player"]
[Result "*"]

1. e4 e5 2. Qh5 Nf6 3. Qxe5+ Be7 *`,

  italian_game: `[Event "Italian Game Opening"]
[Site "Local"]
[Date "2026.01.01"]
[White "White Player"]
[Black "Black Player"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. c3 Nf6 5. d4 exd4 *`,
};

export default function HomePage(): React.JSX.Element {
  const router = useRouter();
  const [pgnText, setPgnText] = useState<string>(SAMPLE_PGNS.qh5_blunder);
  const [fenText, setFenText] = useState<string>(
    "r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
  );
  const [moveText, setMoveText] = useState<string>("Qh5");
  const [inputMode, setInputMode] = useState<"pgn" | "single_move">("pgn");
  const [playerLevel, setPlayerLevel] = useState<string>("intermediate");
  const [useLlm, setUseLlm] = useState<boolean>(false);
  const [apiKey, setApiKey] = useState<string>("");
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setErrorMsg(null);

    try {
      if (inputMode === "pgn") {
        if (!pgnText.trim()) {
          throw new Error("Please enter a valid PGN string.");
        }
        const analysis = await analyzeGame(
          pgnText,
          playerLevel,
          undefined,
          useLlm,
          apiKey || undefined
        );
        sessionStorage.setItem("current_game_analysis", JSON.stringify(analysis));
        router.push(`/analyze/${analysis.game_id}`);
      } else {
        if (!fenText.trim() || !moveText.trim()) {
          throw new Error("Please provide both a valid FEN and move string.");
        }
        const singleAnalysis = await analyzeMove(
          fenText,
          moveText,
          playerLevel,
          useLlm,
          apiKey || undefined
        );
        const wrappedGame = {
          game_id: "single-move",
          moves: [singleAnalysis],
          summary: {
            total_blunders: singleAnalysis.classification === "BLUNDER" ? 1 : 0,
            total_mistakes: singleAnalysis.classification === "MISTAKE" ? 1 : 0,
            total_inaccuracies: singleAnalysis.classification === "INACCURACY" ? 1 : 0,
            key_moments: [singleAnalysis],
            recurring_weaknesses: singleAnalysis.concepts_matched.map((c) => c.concept_id),
          },
        };
        sessionStorage.setItem("current_game_analysis", JSON.stringify(wrappedGame));
        router.push("/analyze/single-move");
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Analysis request failed";
      setErrorMsg(msg);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col items-center justify-center p-6">
      <div className="w-full max-w-2xl bg-slate-900 border border-slate-800 rounded-2xl p-8 shadow-2xl">
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-2 bg-indigo-500/10 border border-indigo-500/20 px-3 py-1 rounded-full text-indigo-300 text-xs font-semibold uppercase tracking-wider mb-3">
            <span>✨</span> Inferential Chess Coaching Engine
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white mb-2">
            Understand the <span className="text-indigo-400">Why</span> in Chess
          </h1>
          <p className="text-slate-400 text-sm max-w-md mx-auto">
            Layered chess cognition: Facts &rarr; Tactical Concepts &rarr; Causal Chains &rarr; Human Coaching.
          </p>
        </div>

        {/* Mode Selector */}
        <div className="flex gap-3 mb-6 bg-slate-950 p-1.5 rounded-xl border border-slate-800">
          <button
            type="button"
            onClick={() => setInputMode("pgn")}
            className={`flex-1 py-2.5 px-4 rounded-lg font-semibold text-xs transition ${
              inputMode === "pgn"
                ? "bg-indigo-600 text-white shadow-md"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Full PGN Game
          </button>
          <button
            type="button"
            onClick={() => setInputMode("single_move")}
            className={`flex-1 py-2.5 px-4 rounded-lg font-semibold text-xs transition ${
              inputMode === "single_move"
                ? "bg-indigo-600 text-white shadow-md"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Single Move FEN
          </button>
        </div>

        {/* Quick Sample Presets */}
        {inputMode === "pgn" && (
          <div className="flex items-center gap-2 mb-4">
            <span className="text-xs text-slate-500 font-medium">Quick Presets:</span>
            <button
              type="button"
              onClick={() => setPgnText(SAMPLE_PGNS.qh5_blunder)}
              className="text-xs bg-slate-800/80 hover:bg-slate-750 text-indigo-300 px-2.5 py-1 rounded border border-slate-700/60 transition"
            >
              Qh5 Blunder
            </button>
            <button
              type="button"
              onClick={() => setPgnText(SAMPLE_PGNS.italian_game)}
              className="text-xs bg-slate-800/80 hover:bg-slate-750 text-emerald-300 px-2.5 py-1 rounded border border-slate-700/60 transition"
            >
              Italian Game
            </button>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Main Input */}
          {inputMode === "pgn" ? (
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                PGN Game Notation
              </label>
              <textarea
                value={pgnText}
                onChange={(e) => setPgnText(e.target.value)}
                placeholder="Paste full PGN game text..."
                rows={6}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl p-3.5 text-xs font-mono text-slate-200 focus:outline-none focus:border-indigo-500 transition resize-none leading-relaxed"
              />
            </div>
          ) : (
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                  FEN Position Before Move
                </label>
                <input
                  type="text"
                  value={fenText}
                  onChange={(e) => setFenText(e.target.value)}
                  placeholder="r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl p-3 text-xs font-mono text-slate-200 focus:outline-none focus:border-indigo-500 transition"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                  Move Played (UCI or SAN)
                </label>
                <input
                  type="text"
                  value={moveText}
                  onChange={(e) => setMoveText(e.target.value)}
                  placeholder="Qh5 or d1h5"
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl p-3 text-xs font-mono text-slate-200 focus:outline-none focus:border-indigo-500 transition"
                />
              </div>
            </div>
          )}

          {/* Skill Level & Optional AI Coach Selector */}
          <div className="bg-slate-950/60 border border-slate-800/80 p-3.5 rounded-xl flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-2">
              <span className="text-slate-400 font-semibold">Target Level:</span>
              <div className="flex gap-1 bg-slate-900 p-1 rounded-lg border border-slate-800">
                {(["beginner", "intermediate", "advanced"] as const).map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setPlayerLevel(lvl)}
                    className={`px-2.5 py-1 rounded capitalize font-medium transition ${
                      playerLevel === lvl
                        ? "bg-indigo-600 text-white font-bold"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {lvl}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center gap-2">
              <label className="flex items-center gap-2 cursor-pointer text-slate-300">
                <input
                  type="checkbox"
                  checked={useLlm}
                  onChange={(e) => setUseLlm(e.target.checked)}
                  className="rounded bg-slate-800 border-slate-700 text-indigo-600 focus:ring-0"
                />
                Claude AI Explanations
              </label>
              {useLlm && (
                <input
                  type="password"
                  placeholder="API Key (optional)"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  className="bg-slate-900 border border-slate-700 text-slate-200 px-2 py-1 rounded w-32 text-[11px] focus:outline-none focus:border-indigo-500"
                />
              )}
            </div>
          </div>

          {/* Error Alert */}
          {errorMsg && (
            <div className="p-3 bg-red-950/50 border border-red-500/40 rounded-xl text-red-300 text-xs flex items-center gap-2">
              <span>⚠️</span>
              <span>{errorMsg}</span>
            </div>
          )}

          {/* Submit Button */}
          <button
            type="submit"
            disabled={isLoading}
            className={`w-full py-3.5 px-6 rounded-xl font-bold text-sm shadow-xl transition flex items-center justify-center gap-2 ${
              isLoading
                ? "bg-indigo-700/50 text-indigo-300 cursor-not-allowed"
                : "bg-indigo-600 hover:bg-indigo-500 text-white shadow-indigo-600/25"
            }`}
          >
            {isLoading ? (
              <>
                <svg
                  className="animate-spin h-4 w-4 text-white"
                  xmlns="http://www.w3.org/2000/svg"
                  fill="none"
                  viewBox="0 0 24 24"
                >
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                  ></circle>
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8v8H4z"
                  ></path>
                </svg>
                Analyzing Cognition Layers...
              </>
            ) : (
              <>Analyze Position &amp; Explanation &rarr;</>
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
