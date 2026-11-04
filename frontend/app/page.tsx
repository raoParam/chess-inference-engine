"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Chess } from "chess.js";
import { analyzeFast, analyzeGame, analyzeMove, toClientPosition } from "../lib/api";
import { StockfishEngine } from "@/lib/engine/stockfishEngine";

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

  englund_trap: `[Event "Englund Gambit Trap"]
[Site "Local"]
[Date "2026.01.01"]
[White "White Player"]
[Black "Black Player"]
[Result "0-1"]

1. d4 e5 2. dxe5 Nc6 3. Nf3 Qe7 4. Bf4 Qb4+ 5. Bd2 Qxb2 6. Bc3 Bb4 7. Qd2 Bxc3 8. Qxc3 Qc1# 0-1`,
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
  const [useLlm, setUseLlm] = useState<boolean>(true);
  const [userProvider, setUserProvider] = useState<string>("gemini");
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
        // Step 1: Instant response using fast tactical engine (~100ms)
        let fastAnalysis;
        try {
          fastAnalysis = await analyzeFast(pgnText, playerLevel);
        } catch {
          // Fallback to direct deep analysis if fast fails
          fastAnalysis = await analyzeGame(
            pgnText,
            playerLevel,
            useLlm,
            apiKey || undefined,
            userProvider
          );
        }

        sessionStorage.setItem("current_game_analysis", JSON.stringify(fastAnalysis));
        sessionStorage.setItem(
          "analysis_meta",
          JSON.stringify({
            pgn: pgnText,
            playerLevel,
            useLlm,
            apiKey: apiKey || undefined,
            userProvider,
            isFast: true,
          })
        );
        router.push(`/analyze/${fastAnalysis.game_id}`);
      } else {
        if (!fenText.trim() || !moveText.trim()) {
          throw new Error("Please provide both a valid FEN and move string.");
        }
        let clientEvals: { before: ReturnType<typeof toClientPosition>; after: ReturnType<typeof toClientPosition> } | undefined = undefined;
        try {
          const chess = new Chess(fenText.trim());
          const moveRes = chess.move(moveText.trim());
          if (moveRes) {
            const fenAfter = chess.fen();
            const engine = new StockfishEngine("lite");
            const evalBefore = await engine.analyze(fenText.trim(), { movetimeMs: 300, multipv: 3 });
            const evalAfter = await engine.analyze(fenAfter, { movetimeMs: 300, multipv: 3 });
            engine.terminate();
            clientEvals = {
              before: toClientPosition(evalBefore, 1),
              after: toClientPosition(evalAfter, 1),
            };
          }
        } catch (engineErr) {
          console.warn("Client engine eval failed, falling back to backend defaults:", engineErr);
        }

        const singleAnalysis = await analyzeMove(
          fenText.trim(),
          moveText.trim(),
          playerLevel,
          useLlm,
          apiKey || undefined,
          userProvider,
          "deep",
          undefined,
          clientEvals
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
    <div className="min-h-screen bg-[#161512] text-[#e0deda] flex flex-col items-center justify-center p-3 sm:p-6">
      <div className="w-full max-w-2xl bg-[#262522] border border-[#363430] rounded-2xl p-4 sm:p-8 shadow-2xl">
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-2 bg-[#1b1a17] border border-[#363430] px-3.5 py-1.5 rounded-full text-[#81b64c] text-xs font-bold uppercase tracking-wider mb-3">
            <span className="w-2 h-2 rounded-full bg-[#81b64c]"></span>
            <span>Game Review &amp; Inference Engine</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white mb-2">
            Understand the <span className="text-[#81b64c]">Why</span> in Chess
          </h1>
          <p className="text-[#a8a6a2] text-sm max-w-md mx-auto">
            Layered chess cognition: Facts &rarr; Tactical Concepts &rarr; Causal Chains &rarr; Actionable Coaching.
          </p>
        </div>

        {/* Mode Selector */}
        <div className="flex gap-2 mb-6 bg-[#1b1a17] p-1.5 rounded-xl border border-[#363430]">
          <button
            type="button"
            onClick={() => setInputMode("pgn")}
            className={`flex-1 py-2.5 px-4 rounded-lg font-bold text-xs transition ${
              inputMode === "pgn"
                ? "bg-[#81b64c] text-white shadow-md"
                : "text-[#a8a6a2] hover:text-white"
            }`}
          >
            Full PGN Game
          </button>
          <button
            type="button"
            onClick={() => setInputMode("single_move")}
            className={`flex-1 py-2.5 px-4 rounded-lg font-bold text-xs transition ${
              inputMode === "single_move"
                ? "bg-[#81b64c] text-white shadow-md"
                : "text-[#a8a6a2] hover:text-white"
            }`}
          >
            Single Move FEN
          </button>
        </div>

        {/* Quick Sample Presets */}
        {inputMode === "pgn" && (
          <div className="flex flex-wrap items-center gap-2 mb-4">
            <span className="text-xs text-[#797774] font-medium">Quick Presets:</span>
            <button
              type="button"
              onClick={() => setPgnText(SAMPLE_PGNS.qh5_blunder)}
              className="text-xs bg-[#1b1a17] hover:bg-[#312f2b] text-[#e0deda] px-3 py-1 rounded border border-[#363430] transition font-medium"
            >
              Qh5 Blunder
            </button>
            <button
              type="button"
              onClick={() => setPgnText(SAMPLE_PGNS.italian_game)}
              className="text-xs bg-[#1b1a17] hover:bg-[#312f2b] text-[#81b64c] px-3 py-1 rounded border border-[#363430] transition font-medium"
            >
              Italian Game
            </button>
            <button
              type="button"
              onClick={() => setPgnText(SAMPLE_PGNS.englund_trap)}
              className="text-xs bg-[#1b1a17] hover:bg-[#312f2b] text-[#e0deda] px-3 py-1 rounded border border-[#363430] transition font-medium"
            >
              Englund Trap
            </button>
            <button
              type="button"
              onClick={async () => {
                try {
                  const t = await navigator.clipboard.readText();
                  if (t.trim()) setPgnText(t);
                } catch {}
              }}
              className="text-xs bg-[#1b1a17] hover:bg-[#312f2b] text-[#e0deda] px-3 py-1 rounded border border-[#363430] transition font-medium"
            >
              Paste
            </button>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Main Input */}
          {inputMode === "pgn" ? (
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-[#a8a6a2] mb-1.5">
                PGN Game Notation
              </label>
              <textarea
                value={pgnText}
                onChange={(e) => setPgnText(e.target.value)}
                placeholder="Paste full PGN game text..."
                rows={6}
                className="w-full bg-[#1b1a17] border border-[#363430] rounded-xl p-3.5 text-xs font-mono text-white focus:outline-none focus:border-[#81b64c] transition resize-none leading-relaxed"
              />
            </div>
          ) : (
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-[#a8a6a2] mb-1.5">
                  FEN Position Before Move
                </label>
                <input
                  type="text"
                  value={fenText}
                  onChange={(e) => setFenText(e.target.value)}
                  placeholder="r1bqkb1r/pppp1ppp/5n2/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 3"
                  className="w-full bg-[#1b1a17] border border-[#363430] rounded-xl p-3 text-xs font-mono text-white focus:outline-none focus:border-[#81b64c] transition"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-[#a8a6a2] mb-1.5">
                  Move Played (UCI or SAN)
                </label>
                <input
                  type="text"
                  value={moveText}
                  onChange={(e) => setMoveText(e.target.value)}
                  placeholder="Qh5 or d1h5"
                  className="w-full bg-[#1b1a17] border border-[#363430] rounded-xl p-3 text-xs font-mono text-white focus:outline-none focus:border-[#81b64c] transition"
                />
              </div>
            </div>
          )}

          {/* Skill Level & Optional AI Coach Selector */}
          <div className="bg-[#1b1a17] border border-[#363430] p-3.5 rounded-xl flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-2">
              <span className="text-[#a8a6a2] font-semibold">Target Level:</span>
              <div className="flex gap-1 bg-[#262522] p-1 rounded-lg border border-[#363430]">
                {(["beginner", "intermediate", "advanced"] as const).map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setPlayerLevel(lvl)}
                    className={`px-2.5 py-1 rounded capitalize font-bold transition ${
                      playerLevel === lvl
                        ? "bg-[#81b64c] text-white"
                        : "text-[#a8a6a2] hover:text-white"
                    }`}
                  >
                    {lvl}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center gap-2">
              <label className="flex items-center gap-2 cursor-pointer text-[#c3c1be] font-medium">
                <input
                  type="checkbox"
                  checked={useLlm}
                  onChange={(e) => setUseLlm(e.target.checked)}
                  className="rounded bg-[#262522] border-[#363430] text-[#81b64c] focus:ring-0 accent-[#81b64c]"
                />
                AI Explanations
              </label>
              {useLlm && (
                <div className="flex flex-wrap items-center gap-1.5 w-full sm:w-auto">
                  <select
                    value={userProvider}
                    onChange={(e) => setUserProvider(e.target.value)}
                    className="bg-[#262522] border border-[#363430] text-white px-2 py-1 rounded text-[11px] focus:outline-none focus:border-[#81b64c]"
                  >
                    <option value="gemini">Gemini</option>
                    <option value="groq">Groq</option>
                    <option value="anthropic">Claude (Anthropic)</option>
                  </select>
                  <input
                    type="password"
                    placeholder="API Key (optional)"
                    value={apiKey}
                    onChange={(e) => setApiKey(e.target.value)}
                    className="bg-[#262522] border border-[#363430] text-white px-2 py-1 rounded w-full sm:w-32 text-[11px] focus:outline-none focus:border-[#81b64c]"
                  />
                </div>
              )}
            </div>
          </div>

          {/* Error Alert */}
          {errorMsg && (
            <div className="p-3 bg-[#fa412d]/15 border border-[#fa412d]/40 rounded-xl text-[#fa412d] text-xs flex items-center gap-2 font-medium">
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
                ? "bg-[#81b64c]/50 text-white/70 cursor-not-allowed border-b-4 border-[#537931]/50"
                : "bg-[#81b64c] hover:bg-[#95c85b] text-white border-b-4 border-[#68953d] active:border-b-0 active:translate-y-1"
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
              <>Start Game Review &rarr;</>
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
