"use client";

import React, { useState, useMemo, useCallback, Suspense, useEffect, useRef } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Chess } from "chess.js";
import ChessBoard from "@/components/ChessBoard";
import EvalBar from "@/components/EvalBar";
import AnalysisLines from "@/components/AnalysisLines";
import ExplanationPanel from "@/components/ExplanationPanel";
import MoveList from "@/components/MoveList";
import MoveStrip from "@/components/MoveStrip";
import SettingsSheet from "@/components/SettingsSheet";
import NavigationShell from "@/components/NavigationShell";
import { useLiveAnalysis, type PositionAnalysisSnapshot } from "@/lib/useLiveAnalysis";
import { MoveAnalysis, explainEvidenceMove } from "@/lib/api";
import { playMoveSound } from "@/lib/audio";
import { LAST_MOVE_TINT } from "@/lib/constants/chessTokens";
import { useEngineSettings } from "@/lib/hooks/useEngineSettings";
import type { EngineLine } from "@/lib/engine/stockfishEngine";
import type { MoveEvidence, PositionEvalEvidence } from "@/lib/types/evidence";

const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

interface PlayedMoveItem extends MoveAnalysis {
  beforeFen: string;
  afterFen: string;
  fromSquare: string;
  toSquare: string;
  beforeEvalEvidence: PositionEvalEvidence;
}

function linesToEvidence(lines: EngineLine[], fallbackDepth = 0): PositionEvalEvidence {
  const first = lines[0];
  return {
    score_cp: first?.cp ?? 0,
    mate_in: first?.mate ?? null,
    depth: first?.depth ?? fallbackDepth,
    best_move_uci: first?.pv?.[0] || "",
    pv: (first?.pv || []).slice(0, 20),
    alt_lines: lines.slice(1, 5).map((line) => ({
      multipv: line.multipv,
      depth: line.depth,
      score_cp: line.cp ?? null,
      mate_in: line.mate ?? null,
      best_move_uci: line.pv?.[0] || "",
      pv: (line.pv || []).slice(0, 20),
    })),
  };
}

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

  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");
  const [playedMoves, setPlayedMoves] = useState<PlayedMoveItem[]>([]);
  const [selectedMoveIndex, setSelectedMoveIndex] = useState<number>(-1);
  const [positionRevision, setPositionRevision] = useState(0);
  const selectedMoveIndexRef = useRef(selectedMoveIndex);
  selectedMoveIndexRef.current = selectedMoveIndex;

  // Centralized engine settings
  const {
    multipv,
    setMultipv,
    movetimeMs,
    setMovetimeMs,
    analysisOn,
    setAnalysisOn,
    showSettings,
    setShowSettings,
    useLlm,
    setUseLlm,
  } = useEngineSettings(true);

  // Explain state
  const [explaining, setExplaining] = useState<"idle" | "loading" | "done" | "failed">("idle");
  const [currentExplanation, setCurrentExplanation] = useState<{ text: string; lesson?: string } | null>(null);

  // Active move item based on selection
  const activeMove = useMemo<PlayedMoveItem | null>(() => {
    if (selectedMoveIndex >= 0 && selectedMoveIndex < playedMoves.length) {
      return playedMoves[selectedMoveIndex];
    }
    return null;
  }, [playedMoves, selectedMoveIndex]);

  // Derived board presentation states
  const activeFen = useMemo(() => {
    if (activeMove) return activeMove.afterFen;
    return initialFenParam || START_FEN;
  }, [activeMove, initialFenParam]);
  const activeFenRef = useRef(activeFen);
  activeFenRef.current = activeFen;
  const positionSnapshot = useMemo<PositionAnalysisSnapshot>(() => {
    let turn: "w" | "b" = "w";
    try {
      turn = new Chess(activeFen).turn();
    } catch {}
    return {
      revision: positionRevision,
      fen: activeFen,
      turn,
      multipv,
      movetimeMs,
    };
  }, [activeFen, positionRevision, multipv, movetimeMs]);

  const activeLastMove = useMemo(() => {
    if (activeMove) {
      return { from: activeMove.fromSquare, to: activeMove.toSquare };
    }
    return undefined;
  }, [activeMove]);

  const activeClassification = useMemo(() => {
    return activeMove?.classification;
  }, [activeMove]);

  const activeBadgeSquare = useMemo(() => {
    return activeMove?.toSquare;
  }, [activeMove]);

  const activeLastMoveColor = useMemo(() => {
    if (!activeClassification) return undefined;
    return LAST_MOVE_TINT[String(activeClassification).toUpperCase()];
  }, [activeClassification]);

  // Live Stockfish analysis hook runs on the active board position
  const { lines, depth, snapshot: analyzedSnapshot } = useLiveAnalysis(
    analysisOn ? positionSnapshot : null
  );

  // Handle piece drop on board with interactive branching and sound feedback
  const handlePieceDrop = useCallback(
    (sourceSquare: string, targetSquare: string, promotion: "q" | "r" | "b" | "n" = "q"): boolean => {
      const beforeFen = activeFenRef.current;

      const nextGame = new Chess(beforeFen);
      try {
        const move = nextGame.move({
          from: sourceSquare,
          to: targetSquare,
          promotion,
        });

        if (move) {
          const newFen = nextGame.fen();
          activeFenRef.current = newFen;
          setPositionRevision((revision) => revision + 1);
          setCurrentExplanation(null);
          setExplaining("idle");

          // Play tactile synthesized audio feedback
          const isCap = Boolean(move.captured);
          const isChkMate = nextGame.isCheckmate();
          const isChk = nextGame.inCheck() && !isChkMate;
          const isCastle = move.san.startsWith("O-O");
          playMoveSound(isCap, isChk, isChkMate, isCastle);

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

          const moveObj: PlayedMoveItem = {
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
            beforeFen,
            afterFen: newFen,
            fromSquare: sourceSquare,
            toSquare: targetSquare,
            beforeEvalEvidence: linesToEvidence(lines, depth),
          };

          // Slice forward history if player made a move from a previous move
          setPlayedMoves((prev) => {
            const selectedIndex = selectedMoveIndexRef.current;
            const baseHistory = selectedIndex >= 0 ? prev.slice(0, selectedIndex + 1) : [];
            const newIndex = baseHistory.length;
            selectedMoveIndexRef.current = newIndex;
            setSelectedMoveIndex(newIndex);
            return [...baseHistory, moveObj];
          });

          return true;
        }
      } catch {
        return false;
      }
      return false;
    },
    [activeMove, initialFenParam, lines, depth, playedMoves, selectedMoveIndex]
  );

  const handleReset = () => {
    activeFenRef.current = initialFenParam || START_FEN;
    setPositionRevision((revision) => revision + 1);
    setPlayedMoves([]);
    setSelectedMoveIndex(-1);
    setCurrentExplanation(null);
    setExplaining("idle");
  };

  const handleTakeBack = useCallback(() => {
    if (playedMoves.length === 0) return;
    const targetIdx = selectedMoveIndex >= 0 ? selectedMoveIndex : playedMoves.length - 1;
    const nextMoves = playedMoves.slice(0, targetIdx);
    const nextFen = nextMoves.length > 0
      ? nextMoves[nextMoves.length - 1].afterFen
      : (initialFenParam || START_FEN);
    activeFenRef.current = nextFen;
    setPositionRevision((revision) => revision + 1);
    setPlayedMoves(nextMoves);
    setSelectedMoveIndex(nextMoves.length - 1);
    setCurrentExplanation(null);
    setExplaining("idle");
  }, [playedMoves, selectedMoveIndex, initialFenParam]);

  const handleSelectMove = useCallback(
    (idx: number) => {
      if (idx >= 0 && idx < playedMoves.length) {
        const m = playedMoves[idx];
        const san = m.move_san || "";
        const uci = m.move_uci || "";
        const isCap = san.includes("x");
        const isChkMate = san.includes("#");
        const isChk = san.includes("+") && !isChkMate;
        const isCastle = san.startsWith("O-O") || uci === "e1g1" || uci === "e1c1" || uci === "e8g8" || uci === "e8c8";
        playMoveSound(isCap, isChk, isChkMate, isCastle);
        activeFenRef.current = m.afterFen;
        setPositionRevision((revision) => revision + 1);
        setSelectedMoveIndex(idx);
        setCurrentExplanation(null);
        setExplaining("idle");
      }
    },
    [playedMoves]
  );

  const handlePrev = useCallback(() => {
    if (selectedMoveIndex > 0) {
      handleSelectMove(selectedMoveIndex - 1);
    } else if (selectedMoveIndex === 0) {
      activeFenRef.current = initialFenParam || START_FEN;
      setPositionRevision((revision) => revision + 1);
      setSelectedMoveIndex(-1);
      setCurrentExplanation(null);
      setExplaining("idle");
    }
  }, [selectedMoveIndex, handleSelectMove, initialFenParam]);

  const handleNext = useCallback(() => {
    if (selectedMoveIndex < playedMoves.length - 1) {
      handleSelectMove(selectedMoveIndex + 1);
    }
  }, [selectedMoveIndex, playedMoves.length, handleSelectMove]);

  const handleFirst = useCallback(() => {
    activeFenRef.current = initialFenParam || START_FEN;
    setPositionRevision((revision) => revision + 1);
    setSelectedMoveIndex(-1);
    setCurrentExplanation(null);
    setExplaining("idle");
  }, [initialFenParam]);

  const handleLast = useCallback(() => {
    if (playedMoves.length > 0) {
      handleSelectMove(playedMoves.length - 1);
    }
  }, [playedMoves.length, handleSelectMove]);

  // Keyboard navigation with ArrowLeft / ArrowRight / Home / End / f
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        handlePrev();
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        handleNext();
      } else if (e.key === "Home" || e.key === "ArrowUp") {
        e.preventDefault();
        handleFirst();
      } else if (e.key === "End" || e.key === "ArrowDown") {
        e.preventDefault();
        handleLast();
      } else if (e.key === "f" || e.key === "F") {
        toggleOrientation();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [handlePrev, handleNext, handleFirst, handleLast]);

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
    if (
      !analyzedSnapshot ||
      analyzedSnapshot.revision !== positionRevision ||
      analyzedSnapshot.fen !== activeFen
    ) return null;
    try {
      const g = new Chess(activeFen);
      if (g.isGameOver()) return null;

      if (lines && lines.length > 0 && lines[0]?.pv && lines[0].pv.length > 0) {
        const uci = lines[0].pv[0];
        if (uci && uci.length >= 4) {
          const move = g.move({
            from: uci.slice(0, 2),
            to: uci.slice(2, 4),
            promotion: uci.length > 4 ? uci[4] : undefined,
          });
          if (move) return { from: move.from, to: move.to };
        }
      }
    } catch {}
    return null;
  }, [activeFen, lines, analyzedSnapshot, positionRevision]);

  // Current analysis display for Coach Card
  const activeAnalysis = useMemo<MoveAnalysis>(() => {
    if (activeMove) {
      if (currentExplanation) {
        return {
          ...activeMove,
          explanation: currentExplanation.text,
          lesson: currentExplanation.lesson || activeMove.lesson,
          explanation_source: "llm",
        };
      }
      return activeMove;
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
  }, [activeMove, currentExplanation, lines, currentEvalVal]);

  // On-demand AI move explanation using grounded pre-move position
  const handleExplain = async () => {
    if (explaining === "loading") return;
    if (!activeMove || !activeMove.beforeFen || !activeMove.move_san) return;

    const moveIndex = selectedMoveIndex;
    setExplaining("loading");
    try {
      const evidence: MoveEvidence = {
        index: selectedMoveIndex,
        turn: activeMove.beforeFen.split(" ")[1] === "b" ? "b" : "w",
        san: activeMove.move_san,
        uci: activeMove.move_uci,
        fen_before: activeMove.beforeFen,
        fen_after: activeMove.afterFen,
        eval_before: activeMove.beforeEvalEvidence,
        eval_after: linesToEvidence(lines, depth),
        stage: 2,
      };
      const res = await explainEvidenceMove(evidence, "intermediate", undefined, "gemini");
      if (res && res.explanation) {
        setCurrentExplanation({ text: res.explanation, lesson: res.lesson });
        setExplaining("done");

        // Persist explanation in playedMoves state so navigating back preserves it
        setPlayedMoves((prev) => {
          const next = [...prev];
          if (next[moveIndex]) {
            next[moveIndex] = {
              ...next[moveIndex],
              explanation: res.explanation,
              lesson: res.lesson || next[moveIndex].lesson,
              explanation_source: "llm",
            };
          }
          return next;
        });
      } else {
        setExplaining("failed");
      }
    } catch (err) {
      console.warn("Explain move failed:", err);
      setExplaining("failed");
    }
  };

  return (
    <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 max-w-7xl mx-auto w-full gap-3">
      {/* Top Header */}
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

      {/* Unified Responsive Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start flex-1 min-h-0 w-full max-w-[540px] lg:max-w-none mx-auto">
        {/* Left Column on Desktop / Bottom Block on Mobile: EvalBar + Chessboard + MoveStrip */}
        <section className="order-2 lg:order-1 col-span-1 lg:col-span-7 xl:col-span-8 flex flex-col items-center gap-2 w-full">
          <div className="w-full max-w-[540px]">
            <EvalBar
              orientation="horizontal"
              boardOrientation={boardOrientation}
              evalBefore={currentEvalVal}
              evalAfter={currentEvalVal}
              evaluation={currentEvalVal}
              classification={activeClassification}
              fen={activeFen}
              liveMate={lines[0]?.mate}
              continuation={activeMove?.continuation || lines[0]?.pv}
            />
          </div>

          <div className="w-full max-w-[540px]">
            <ChessBoard
              id="analysis-board"
              position={activeFen}
              boardOrientation={boardOrientation}
              onPieceDrop={handlePieceDrop}
              lastMove={activeLastMove}
              lastMoveColor={activeLastMoveColor}
              classification={activeClassification}
              badgeSquare={activeBadgeSquare}
              bestMoveArrow={bestMoveArrow}
              mode="interactive"
            />
          </div>

          {/* MoveStrip for mobile viewports */}
          <div className="w-full max-w-[540px] h-11 lg:hidden">
            <MoveStrip
              moves={playedMoves}
              selectedMoveIndex={selectedMoveIndex}
              onSelectMove={handleSelectMove}
              onPrev={handlePrev}
              onNext={handleNext}
              canPrev={selectedMoveIndex >= 0}
              canNext={selectedMoveIndex < playedMoves.length - 1}
            />
          </div>
        </section>

        {/* Right Column on Desktop / Top Block on Mobile: AnalysisLines + ExplanationPanel + MoveList */}
        <section className="order-1 lg:order-2 col-span-1 lg:col-span-5 xl:col-span-4 flex flex-col gap-3 w-full">
          <div className="order-1 lg:order-2 w-full">
            <AnalysisLines
              fen={activeFen}
              lines={lines}
              depth={depth}
              multipv={multipv}
              enabled={analysisOn}
              waiting={false}
            />
          </div>

          <div className="order-2 lg:order-1 w-full">
            <ExplanationPanel
              analysis={activeAnalysis}
              onExplain={handleExplain}
              explainState={explaining === "idle" ? undefined : explaining}
              aiWaiting={explaining === "loading"}
              emptyText="Explore moves freely on the board"
              fen={activeFen}
              liveMate={lines[0]?.mate}
            />
          </div>

          <div className="order-3 hidden lg:block w-full">
            <MoveList
              moves={playedMoves}
              selectedMoveIndex={selectedMoveIndex}
              onSelectMove={handleSelectMove}
            />
          </div>
        </section>
      </div>

      <SettingsSheet
        open={showSettings}
        onClose={() => setShowSettings(false)}
        useLlm={useLlm}
        onToggleLlm={setUseLlm}
        multipv={multipv}
        onMultipvChange={setMultipv}
        movetimeMs={movetimeMs}
        onMovetimeChange={setMovetimeMs}
        analysisOn={analysisOn}
        onAnalysisOnChange={setAnalysisOn}
      />
    </div>
  );
}
