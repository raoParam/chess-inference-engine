"use client";

import React, { useState, useMemo, useCallback, Suspense, useEffect } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Chess, Square } from "chess.js";
import ChessBoard from "@/components/ChessBoard";
import EvalBar from "@/components/EvalBar";
import AnalysisLines from "@/components/AnalysisLines";
import ExplanationPanel from "@/components/ExplanationPanel";
import MoveList from "@/components/MoveList";
import MoveStrip from "@/components/MoveStrip";
import SettingsSheet from "@/components/SettingsSheet";
import NavigationShell from "@/components/NavigationShell";
import { useLiveAnalysis } from "@/lib/useLiveAnalysis";
import { MoveAnalysis, explainMove, analyzeMove, toClientPosition } from "@/lib/api";
import { getSharedEngine } from "@/lib/engine/shared";

const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

export default function AnalyseInteractivePage(): React.JSX.Element {
  return (
    <NavigationShell>
      <Suspense
        fallback={
          <div className="flex-1 min-h-[400px] flex items-center justify-center">
            <div className="w-8 h-8 border-2 border-[#81b64c] border-t-transparent rounded-full animate-spin" />
          </div>
        }
      >
        <AnalyseInteractiveContent />
      </Suspense>
    </NavigationShell>
  );
}

function AnalyseInteractiveContent(): React.JSX.Element {
  const searchParams = useSearchParams();
  const initialFenParam = searchParams.get("fen");

  const [game, setGame] = useState<Chess>(() => {
    const c = new Chess();
    if (initialFenParam) {
      try {
        c.load(initialFenParam);
      } catch {}
    }
    return c;
  });

  const [currentFen, setCurrentFen] = useState<string>(() => game.fen());
  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");
  const [lastMoveSquares, setLastMoveSquares] = useState<{ from: string; to: string } | undefined>(undefined);
  const [playedMoves, setPlayedMoves] = useState<MoveAnalysis[]>([]);
  const [selectedMoveIndex, setSelectedMoveIndex] = useState<number>(-1);

  // Engine settings
  const [multipv, setMultipv] = useState<number>(3);
  const [movetimeMs, setMovetimeMs] = useState<number>(3000);
  const [analysisOn, setAnalysisOn] = useState<boolean>(true);
  const [showSettings, setShowSettings] = useState<boolean>(false);
  const [useLlm, setUseLlm] = useState<boolean>(true);

  // Explain state
  const [explaining, setExplaining] = useState<"idle" | "loading" | "done" | "failed">("idle");
  const [currentExplanation, setCurrentExplanation] = useState<{ text: string; lesson?: string } | null>(null);

  // Live Stockfish analysis hook
  const { lines, depth } = useLiveAnalysis(currentFen, {
    enabled: analysisOn,
    multipv,
    movetimeMs,
  });

  // Handle piece drop on board
  const handlePieceDrop = useCallback(
    (sourceSquare: string, targetSquare: string): boolean => {
      const beforeFen = game.fen();
      const nextGame = new Chess(beforeFen);
      try {
        const move = nextGame.move({
          from: sourceSquare,
          to: targetSquare,
          promotion: "q",
        });

        if (move) {
          setGame(nextGame);
          const newFen = nextGame.fen();
          setCurrentFen(newFen);
          setLastMoveSquares({ from: sourceSquare, to: targetSquare });
          setCurrentExplanation(null);
          setExplaining("idle");

          const moveUci = sourceSquare + targetSquare + (move.promotion || "");
          const topMoveUci = lines[0]?.pv?.[0] || "";
          const isTopMove = topMoveUci === moveUci;
          const evalBefore = lines[0]?.cp ? lines[0].cp / 100 : 0.2;

          let provisionalClass: MoveAnalysis["classification"] = "GOOD";
          if (isTopMove) {
            provisionalClass = "BEST";
          } else if (lines.length > 1 && lines[1]?.pv?.[0] === moveUci) {
            provisionalClass = "EXCELLENT";
          } else if (lines.length > 2 && lines[2]?.pv?.[0] === moveUci) {
            provisionalClass = "GOOD";
          }

          const moveObj: MoveAnalysis = {
            move_san: move.san,
            move_uci: moveUci,
            classification: provisionalClass,
            eval_before: evalBefore,
            eval_after: evalBefore,
            eval_delta: 0,
            best_move: topMoveUci || move.san,
            best_move_explanation: isTopMove ? "Matches the top engine choice." : "Active piece play and central control.",
            continuation: lines[0]?.pv || [],
            position_delta: {} as any,
            concepts_matched: [],
            reasoning_chain: [],
            explanation: `Played ${move.san}. Controls key squares and develops tactical activity.`,
            lesson: "Maintain coordination between pieces as you develop.",
            explanation_source: "template",
          };

          const moveIdx = playedMoves.length;
          setPlayedMoves((prev) => [...prev, moveObj]);
          setSelectedMoveIndex(moveIdx);

          // Asynchronously compute exact classification and concepts via engine & backend
          (async () => {
            try {
              const engine = getSharedEngine();
              engine.stop();
              const before = await engine.analyze(beforeFen, { movetimeMs: 300 });
              const after = await engine.analyze(newFen, { movetimeMs: 300 });
              const res = await analyzeMove(
                beforeFen,
                move.san,
                undefined,
                false,
                undefined,
                "gemini",
                "deep",
                undefined,
                {
                  before: toClientPosition(before, 1),
                  after: toClientPosition(after, 1),
                }
              );
              if (res && res.classification) {
                setPlayedMoves((prev) => {
                  const next = [...prev];
                  if (next[moveIdx]) {
                    next[moveIdx] = {
                      ...next[moveIdx],
                      ...res,
                      classification: res.classification,
                      eval_before: res.eval_before,
                      eval_after: res.eval_after,
                      eval_delta: res.eval_delta,
                      best_move: res.best_move || next[moveIdx].best_move,
                      best_move_explanation: res.best_move_explanation || next[moveIdx].best_move_explanation,
                      explanation: res.explanation || next[moveIdx].explanation,
                      lesson: res.lesson || next[moveIdx].lesson,
                      reasoning_chain: res.reasoning_chain || next[moveIdx].reasoning_chain,
                    };
                  }
                  return next;
                });
              }
            } catch (err) {
              console.warn("Async move classification failed:", err);
            }
          })();

          return true;
        }
      } catch {
        return false;
      }
      return false;
    },
    [game, lines, playedMoves.length]
  );

  const handleReset = () => {
    const fresh = new Chess(START_FEN);
    setGame(fresh);
    setCurrentFen(START_FEN);
    setLastMoveSquares(undefined);
    setPlayedMoves([]);
    setSelectedMoveIndex(-1);
    setCurrentExplanation(null);
    setExplaining("idle");
  };

  const handleTakeBack = () => {
    const history = game.history();
    if (history.length === 0) return;
    const fresh = new Chess();
    for (let i = 0; i < history.length - 1; i++) {
      fresh.move(history[i]);
    }
    setGame(fresh);
    setCurrentFen(fresh.fen());
    setPlayedMoves((prev) => prev.slice(0, -1));
    setSelectedMoveIndex((prev) => Math.max(-1, prev - 1));
    setCurrentExplanation(null);
    setExplaining("idle");
  };

  const toggleOrientation = () => {
    setBoardOrientation((prev) => (prev === "white" ? "black" : "white"));
  };

  // Best eval for EvalBar
  const currentEvalVal = useMemo(() => {
    if (lines.length === 0) return 0.2;
    const top = lines[0];
    if (top.mate !== null && top.mate !== 0) {
      return top.mate > 0 ? 999.0 : -999.0;
    }
    return (top.cp ?? 0) / 100.0;
  }, [lines]);

  // Only show the best move green arrow
  const bestMoveArrow = useMemo(() => {
    try {
      const g = new Chess(currentFen);
      if (g.isGameOver()) return null;

      if (lines && lines.length > 0 && lines[0]?.pv && lines[0].pv.length > 0) {
        const uci = lines[0].pv[0];
        if (uci && uci.length >= 4) {
          return { from: uci.slice(0, 2), to: uci.slice(2, 4) };
        }
      }
    } catch {}
    return null;
  }, [currentFen, lines]);

  // Current analysis display for Coach Card
  const activeAnalysis = useMemo<MoveAnalysis>(() => {
    if (selectedMoveIndex >= 0 && playedMoves[selectedMoveIndex]) {
      const pm = playedMoves[selectedMoveIndex];
      if (currentExplanation) {
        return {
          ...pm,
          explanation: currentExplanation.text,
          lesson: currentExplanation.lesson || pm.lesson,
          explanation_source: "llm",
        };
      }
      return pm;
    }

    const topMove = lines[0]?.pv?.[0] || "";
    const base: MoveAnalysis = {
      move_san: "",
      move_uci: "",
      classification: "BOOK",
      eval_before: currentEvalVal,
      eval_after: currentEvalVal,
      eval_delta: 0,
      best_move: topMove,
      best_move_explanation: "Top engine choice.",
      continuation: lines[0]?.pv || [],
      position_delta: {} as any,
      concepts_matched: [],
      reasoning_chain: [],
      explanation: "Make a move on the board to see classification and AI coach analysis.",
      lesson: "Control the center, develop knights and bishops, and ensure king safety.",
      explanation_source: "template",
    };
    return base;
  }, [selectedMoveIndex, playedMoves, lines, currentEvalVal, currentExplanation]);

  const handleExplain = async () => {
    setExplaining("loading");
    try {
      const res = await explainMove(activeAnalysis, currentFen, undefined, "gemini");
      if (res && res.explanation) {
        setCurrentExplanation({ text: res.explanation, lesson: res.lesson });
        setExplaining("done");
      } else {
        setExplaining("failed");
      }
    } catch {
      setExplaining("failed");
    }
  };

  return (
    <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 max-w-7xl mx-auto w-full gap-3">
      {/* Top Header matching Screenshot 7 & 8 */}
      <header className="px-3 py-2 flex items-center justify-between border-b border-[#363430] bg-[#1b1a17] rounded-xl shadow-md">
        <div className="flex items-center gap-2">
          <Link
            href="/"
            aria-label="Back to home"
            className="p-1.5 rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors"
            title="Back to home"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
          </Link>
          {playedMoves.length > 0 && (
            <div className="flex items-center gap-1">
              <button
                onClick={handleTakeBack}
                title="Take back last move"
                className="px-2 py-1 rounded-md text-xs font-semibold bg-[#262522] hover:bg-[#363430] text-[#e0deda] border border-[#363430] transition-colors"
              >
                ↩ Take Back
              </button>
              <button
                onClick={handleReset}
                title="Reset board to start"
                className="px-2 py-1 rounded-md text-xs font-semibold bg-[#262522] hover:bg-[#363430] text-[#e0deda] border border-[#363430] transition-colors"
              >
                ↺ Reset
              </button>
            </div>
          )}
        </div>

        <h1 className="text-base sm:text-lg font-bold text-white tracking-wide">Analysis</h1>

        <div className="flex items-center gap-1">
          <button
            onClick={toggleOrientation}
            title="Flip board orientation"
            className="p-1.5 rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4" />
            </svg>
          </button>
          <button
            onClick={() => setShowSettings(true)}
            title="Engine Settings"
            className="p-1.5 rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
          </button>
        </div>
      </header>

      {/* Desktop Layout matching Screenshot 7 */}
      <div className="hidden lg:grid grid-cols-12 gap-5 items-start flex-1 min-h-0">
        {/* Left Column: Horizontal EvalBar above Chessboard */}
        <section className="col-span-7 xl:col-span-8 flex flex-col items-center gap-2">
          <div className="w-full max-w-[540px]">
            <EvalBar
              orientation="horizontal"
              evalAfter={currentEvalVal}
              evaluation={currentEvalVal}
              fen={currentFen}
              liveMate={lines[0]?.mate}
              continuation={lines[0]?.pv}
            />
          </div>

          <div className="w-full max-w-[540px] aspect-square rounded-xl overflow-hidden border border-[#363430] shadow-2xl bg-[#262522]">
            <ChessBoard
              position={currentFen}
              boardOrientation={boardOrientation}
              onPieceDrop={handlePieceDrop}
              lastMove={lastMoveSquares}
              bestMoveArrow={bestMoveArrow}
              mode="interactive"
            />
          </div>
        </section>

        {/* Right Column: Coach Card + Engine Lines + MOVES & QUALITY */}
        <section className="col-span-5 xl:col-span-4 flex flex-col gap-3">
          {/* Top Panel: Coach / Recommendation Card */}
          <ExplanationPanel
            analysis={activeAnalysis}
            onExplain={handleExplain}
            explainState={explaining === "idle" ? undefined : explaining}
            aiWaiting={explaining === "loading"}
            emptyText="Explore moves freely on the board"
            fen={currentFen}
            liveMate={lines[0]?.mate}
          />

          {/* Middle Panel: Alternative Engine Lines */}
          <AnalysisLines
            fen={currentFen}
            lines={lines}
            depth={depth}
            multipv={multipv}
            enabled={analysisOn}
            waiting={false}
          />

          {/* Bottom Panel: MOVES & QUALITY Paired Table */}
          <MoveList
            moves={playedMoves}
            selectedMoveIndex={selectedMoveIndex}
            onSelectMove={(idx) => setSelectedMoveIndex(idx)}
          />
        </section>
      </div>

      {/* Mobile Layout matching Screenshot 8 */}
      <div className="lg:hidden flex flex-col gap-3 items-center flex-1 min-h-0 w-full max-w-[540px] mx-auto">
        {/* 1. Engine Lines Card */}
        <div className="w-full">
          <AnalysisLines
            fen={currentFen}
            lines={lines}
            depth={depth}
            multipv={multipv}
            enabled={analysisOn}
            waiting={false}
          />
        </div>

        {/* 2. Coach / Recommendation Card */}
        <div className="w-full">
          <ExplanationPanel
            analysis={activeAnalysis}
            onExplain={handleExplain}
            explainState={explaining === "idle" ? undefined : explaining}
            aiWaiting={explaining === "loading"}
            emptyText="Explore moves freely on the board"
            fen={currentFen}
            liveMate={lines[0]?.mate}
          />
        </div>

        {/* 3. Horizontal EvalBar directly above board */}
        <div className="w-full">
          <EvalBar
            orientation="horizontal"
            evalAfter={currentEvalVal}
            evaluation={currentEvalVal}
            fen={currentFen}
            liveMate={lines[0]?.mate}
            continuation={lines[0]?.pv}
          />
        </div>

        {/* 4. Interactive Chessboard */}
        <div className="w-full aspect-square rounded-xl overflow-hidden border border-[#363430] shadow-2xl bg-[#262522]">
          <ChessBoard
            position={currentFen}
            boardOrientation={boardOrientation}
            onPieceDrop={handlePieceDrop}
            lastMove={lastMoveSquares}
            bestMoveArrow={bestMoveArrow}
            mode="interactive"
          />
        </div>

        {/* 5. Move Navigation Strip with < and > */}
        <div className="w-full h-11">
          <MoveStrip
            moves={playedMoves}
            selectedMoveIndex={selectedMoveIndex}
            onSelectMove={(idx) => setSelectedMoveIndex(idx)}
            onPrev={handleTakeBack}
            onNext={() => {}}
            canPrev={playedMoves.length > 0}
            canNext={false}
          />
        </div>
      </div>

      <SettingsSheet
        open={showSettings}
        onClose={() => setShowSettings(false)}
        useLlm={useLlm}
        onToggleLlm={setUseLlm}
        multipv={multipv}
        onMultipvChange={(n) => {
          setMultipv(n);
          try {
            const saved = JSON.parse(localStorage.getItem("mw_engine_settings") || "{}");
            localStorage.setItem("mw_engine_settings", JSON.stringify({ ...saved, multipv: n }));
          } catch {}
        }}
        movetimeMs={movetimeMs}
        onMovetimeChange={(ms) => {
          setMovetimeMs(ms);
          try {
            const saved = JSON.parse(localStorage.getItem("mw_engine_settings") || "{}");
            localStorage.setItem("mw_engine_settings", JSON.stringify({ ...saved, movetimeMs: ms }));
          } catch {}
        }}
        analysisOn={analysisOn}
        onAnalysisOnChange={(v) => {
          setAnalysisOn(v);
          try {
            const saved = JSON.parse(localStorage.getItem("mw_engine_settings") || "{}");
            localStorage.setItem("mw_engine_settings", JSON.stringify({ ...saved, analysisOn: v }));
          } catch {}
        }}
      />
    </div>
  );
}
