"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import NavigationShell from "@/components/NavigationShell";
import { StockfishEngine } from "@/lib/engine/stockfishEngine";
import { parsePgn, scanGame, FAST_PRESET } from "@/lib/engine/gameAnalysis";
import { analyzeGameWithEvals } from "@/lib/api";

const SAMPLE_PGNS = {
  englund_trap: `[Event "Englund Gambit Trap"]
[Site "Local"]
[Date "2026.01.01"]
[White "White Player"]
[Black "Black Player"]
[Result "0-1"]

1. d4 e5 2. dxe5 Nc6 3. Nf3 Qe7 4. Bf4 Qb4+ 5. Bd2 Qxb2 6. Bc3 Bb4 7. Qd2 Bxc3 8. Qxc3 Qc1# 0-1`,

  opera_game: `[Event "Morphy's Opera Game"]
[Site "Paris"]
[Date "1858.??.??"]
[White "Paul Morphy"]
[Black "Duke Karl & Count Isouard"]
[Result "1-0"]

1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5 + Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0`,

  qh5_blunder: `[Event "Queen Blunder Demo"]
[Site "Local"]
[Date "2026.01.01"]
[White "White Player"]
[Black "Black Player"]
[Result "*"]

1. e4 e5 2. Qh5 Nf6 3. Qxe5+ Be7 *`,

  italian_game: `[Event "Italian Game"]
[Site "Local"]
[Date "2026.01.01"]
[White "White Player"]
[Black "Black Player"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. c3 Nf6 5. d4 exd4 6. cxd4 Bb4+ *`,
};

export default function HomePage(): React.JSX.Element {
  const router = useRouter();

  const [pgnText, setPgnText] = useState<string>(SAMPLE_PGNS.englund_trap);
  const [useLlm, setUseLlm] = useState<boolean>(true);
  const [userProvider, setUserProvider] = useState<string>("gemini");
  const [apiKey, setApiKey] = useState<string>("");

  // Analysis progress state
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [progressStatus, setProgressStatus] = useState<string>("");
  const [progressPct, setProgressPct] = useState<number>(0);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Handle Full PGN Analysis
  const handleAnalyzePgn = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!pgnText.trim()) {
      setErrorMsg("Please enter a valid PGN game notation.");
      return;
    }

    setIsAnalyzing(true);
    setErrorMsg(null);
    setProgressStatus("Initializing Stockfish 19 engine in browser...");
    setProgressPct(5);

    const engine = new StockfishEngine("lite", 16);

    try {
      const parsed = parsePgn(pgnText);
      if (!parsed.fens || parsed.fens.length <= 1) {
        throw new Error("PGN must contain at least one legal move.");
      }

      const totalPositions = parsed.fens.length;
      setProgressStatus(`Analyzing ${totalPositions} positions with Stockfish...`);

      // Run complete Stockfish evaluation in client browser
      const finalEvals = await scanGame(
        engine,
        parsed.fens,
        FAST_PRESET,
        (p) => {
          if (p.phase === 1) {
            const pct = Math.round((p.done / p.total) * 75);
            setProgressPct(Math.max(10, pct));
            setProgressStatus(`Stockfish evaluation: move ${p.done} of ${p.total} (${pct}%)`);
          } else {
            const pct = 75 + Math.round((p.done / p.total) * 20);
            setProgressPct(Math.min(95, pct));
            setProgressStatus(`Deepening critical tactical moments (${p.done}/${p.total})...`);
          }
        }
      );

      setProgressStatus("Computing inferential move classifications...");
      setProgressPct(98);

      // Send client evaluations to backend inference layer
      const res = await analyzeGameWithEvals(pgnText, finalEvals);

      // Store complete ready-to-display analysis in sessionStorage
      sessionStorage.setItem("current_game_analysis", JSON.stringify(res));
      sessionStorage.setItem(
        "analysis_meta",
        JSON.stringify({
          pgn: pgnText,
          useLlm,
          apiKey: apiKey || undefined,
          userProvider,
          isFast: false,
        })
      );

      setProgressPct(100);
      setProgressStatus("Analysis complete! Loading review...");

      // Navigate to /analyse/:id as required
      router.push(`/analyse/${res.game_id}`);
    } catch (err: unknown) {
      console.error("Analysis failed:", err);
      const msg = err instanceof Error ? err.message : "Analysis failed. Please verify PGN syntax.";
      setErrorMsg(msg);
      setIsAnalyzing(false);
    } finally {
      engine.terminate();
    }
  };

  return (
    <NavigationShell>
      <div className="flex-1 p-4 sm:p-6 md:p-8 max-w-3xl mx-auto w-full flex flex-col gap-5 justify-center">
        {/* Compact Header */}
        <div className="flex items-center justify-between pb-3 border-b border-[#2d2b27]">
          <div className="flex items-center gap-2.5">
            <img
              src="/icon.png"
              alt="Chesslysis Logo"
              className="w-8 h-8 sm:w-9 sm:h-9 rounded-xl object-contain shadow-md"
            />
            <div>
              <h1 className="text-xl sm:text-2xl font-black text-white tracking-tight">Chesslysis</h1>
              <p className="text-xs text-[#9e9b94]">Chess Analysis & AI Coach</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-[#262522] border border-[#363430] text-[#81b64c]">
              <span className="w-2 h-2 rounded-full bg-[#81b64c] animate-pulse" />
              Stockfish 19
            </span>
          </div>
        </div>

        {/* Minimal PGN Input Card */}
        <div className="bg-[#262522] border border-[#363430] rounded-2xl p-5 sm:p-6 shadow-xl flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label htmlFor="pgn-input" className="text-sm font-bold text-white flex items-center gap-2">
              <span>PGN Game Notation</span>
            </label>

            {/* Existing PGN Presets */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-[#9e9b94] mr-1">Presets:</span>
              <button
                type="button"
                onClick={() => {
                  setPgnText(SAMPLE_PGNS.englund_trap);
                  setErrorMsg(null);
                }}
                disabled={isAnalyzing}
                className="px-2.5 py-1 text-xs rounded-lg bg-[#1b1a17] hover:bg-[#363430] text-[#e0deda] border border-[#363430] transition-colors disabled:opacity-50"
              >
                Englund Trap
              </button>
              <button
                type="button"
                onClick={() => {
                  setPgnText(SAMPLE_PGNS.opera_game);
                  setErrorMsg(null);
                }}
                disabled={isAnalyzing}
                className="px-2.5 py-1 text-xs rounded-lg bg-[#1b1a17] hover:bg-[#363430] text-[#e0deda] border border-[#363430] transition-colors disabled:opacity-50"
              >
                Opera Game
              </button>
              <button
                type="button"
                onClick={() => {
                  setPgnText(SAMPLE_PGNS.qh5_blunder);
                  setErrorMsg(null);
                }}
                disabled={isAnalyzing}
                className="px-2.5 py-1 text-xs rounded-lg bg-[#1b1a17] hover:bg-[#363430] text-[#e0deda] border border-[#363430] transition-colors disabled:opacity-50"
              >
                Queen Blunder
              </button>
              <button
                type="button"
                onClick={() => {
                  setPgnText(SAMPLE_PGNS.italian_game);
                  setErrorMsg(null);
                }}
                disabled={isAnalyzing}
                className="px-2.5 py-1 text-xs rounded-lg bg-[#1b1a17] hover:bg-[#363430] text-[#e0deda] border border-[#363430] transition-colors disabled:opacity-50"
              >
                Italian Game
              </button>
            </div>
          </div>

          <textarea
            id="pgn-input"
            value={pgnText}
            onChange={(e) => {
              setPgnText(e.target.value);
              setErrorMsg(null);
            }}
            disabled={isAnalyzing}
            rows={8}
            placeholder="Paste PGN text here (e.g. 1. e4 e5 2. Nf3 Nc6 3. Bc4...)"
            className="w-full p-3.5 bg-[#1b1a17] border border-[#363430] rounded-xl text-xs sm:text-sm font-mono text-white placeholder-[#68655e] focus:outline-none focus:border-[#81b64c] transition-colors disabled:opacity-50 resize-y"
          />

          {errorMsg && (
            <div className="p-3 rounded-xl bg-red-900/30 border border-red-500/40 text-red-200 text-xs flex items-center gap-2">
              <span>⚠️</span>
              <span>{errorMsg}</span>
            </div>
          )}

          {/* Progress Card when Analyzing */}
          {isAnalyzing && (
            <div className="p-4 rounded-xl bg-[#1b1a17] border border-[#81b64c]/40 flex flex-col gap-2.5 animate-in fade-in duration-200">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-white flex items-center gap-2">
                  <span className="w-3.5 h-3.5 border-2 border-[#81b64c] border-t-transparent rounded-full animate-spin" />
                  {progressStatus}
                </span>
                <span className="font-bold text-[#81b64c]">{progressPct}%</span>
              </div>
              <div className="w-full h-2 rounded-full bg-[#262522] overflow-hidden">
                <div
                  className="h-full bg-[#81b64c] transition-all duration-200 rounded-full"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
            </div>
          )}

          {/* Analyze Game Button */}
          <button
            type="button"
            onClick={handleAnalyzePgn}
            disabled={isAnalyzing || !pgnText.trim()}
            className="w-full py-3.5 px-6 rounded-xl font-bold text-sm sm:text-base bg-[#81b64c] hover:bg-[#72a342] active:bg-[#638f38] disabled:opacity-50 text-white shadow-lg shadow-[#81b64c]/20 transition-all flex items-center justify-center gap-2"
          >
            {isAnalyzing ? (
              <>
                <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
                <span>Analyzing with Stockfish...</span>
              </>
            ) : (
              <span>Analyze Game</span>
            )}
          </button>
        </div>
      </div>
    </NavigationShell>
  );
}
