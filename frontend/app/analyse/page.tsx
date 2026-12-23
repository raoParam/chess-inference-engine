"use client";

import React, { useState, useMemo, useCallback, Suspense, useEffect, useRef } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Chess, type Move } from "chess.js";
import Link from "next/link";
import ChessBoard from "@/components/ChessBoard";
import { AnalysisHeader, AnalysisWorkspace, AnalysisPlayerRow, MoveNavigation } from "@/components/AnalysisWorkspace";
import EvalBar from "@/components/EvalBar";
import AnalysisLines from "@/components/AnalysisLines";
import ExplanationPanel from "@/components/ExplanationPanel";
import MoveTree from "@/components/MoveTree";
import GameReviewCard from "@/components/GameReviewCard";
import { favouritePgnId } from "@/lib/favouriteGames";
import SettingsSheet from "@/components/SettingsSheet";
import NavigationShell, { useAnalysisFocus } from "@/components/NavigationShell";
import { useLiveAnalysis, type PositionAnalysisSnapshot } from "@/lib/useLiveAnalysis";
import { MoveAnalysis, analyzeEvidenceMove, explainEvidenceMove, withMoveExplanation } from "@/lib/api";
import { LAST_MOVE_TINT } from "@/lib/constants/chessTokens";
import { useEngineSettings } from "@/lib/hooks/useEngineSettings";
import { useOpeningName } from "@/lib/hooks/useOpeningName";
import type { EngineLine } from "@/lib/engine/stockfishEngine";
import { StockfishEngine } from "@/lib/engine/stockfishEngine";
import { analyzePlayedPosition, analyzePosition, toPositionEvalEvidence } from "@/lib/engine/gameAnalysis";
import type { MoveEvidence, PositionEvalEvidence } from "@/lib/types/evidence";

const START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

interface PlayedMoveItem extends MoveAnalysis {
  moveId: string;
  parentId: string | null;
  beforeFen: string;
  afterFen: string;
  fromSquare: string;
  toSquare: string;
  beforeEvalEvidence: PositionEvalEvidence;
  finalEvidence?: MoveEvidence;
  classificationStatus?: "pending" | "analyzing" | "completed" | "failed" | "error";
  explanationState: "not_requested" | "loading" | "completed" | "error";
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

function createPlayedMove(move: Move, moveId: string, parentId: string | null,
  beforeEvalEvidence: PositionEvalEvidence, classificationStatus?: PlayedMoveItem["classificationStatus"]): PlayedMoveItem {
  return {
    moveId,
    parentId,
    move_san: move.san,
    move_uci: move.from + move.to + (move.promotion || ""),
    classification: "",
    classificationStatus,
    explanationState: "not_requested",
    eval_before: 0,
    eval_after: 0,
    eval_delta: 0,
    best_move: "",
    best_move_explanation: "",
    continuation: [],
    position_delta: {} as any,
    concepts_matched: [],
    reasoning_chain: [],
    explanation: "",
    lesson: "",
    explanation_source: "template",
    beforeFen: move.before,
    afterFen: move.after,
    fromSquare: move.from,
    toSquare: move.to,
    beforeEvalEvidence,
  };
}

function initialSolution(fen: string, solution: string | null): PlayedMoveItem[] {
  const moves: PlayedMoveItem[] = [];
  if (!solution) return moves;
  try {
    const board = new Chess(fen);
    for (const uci of solution.split(" ")) {
      const move = board.move(uci);
      moves.push(createPlayedMove(move, `solution-${moves.length}`, moves.at(-1)?.moveId ?? null, linesToEvidence([])));
    }
  } catch { return []; }
  return moves;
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
        <AnalyseInteractiveRoute />
      </Suspense>
    </NavigationShell>
  );
}

function AnalyseInteractiveRoute() {
  const searchParams = useSearchParams();
  return <AnalyseInteractiveContent key={searchParams.toString()} searchParams={searchParams} />;
}

function AnalyseInteractiveContent({ searchParams }: { searchParams: ReturnType<typeof useSearchParams> }): React.JSX.Element {
  const router = useRouter();
  const initialFenParam = useMemo(() => {
    const fen = searchParams.get("fen");
    try { return fen ? new Chess(fen).fen() : null; } catch { return null; }
  }, [searchParams]);
  const puzzleId = searchParams.get("puzzle");
  const solution = useMemo(() => initialSolution(initialFenParam || START_FEN, searchParams.get("solution")), [initialFenParam, searchParams]);

  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">(searchParams.get("orientation") === "black" ? "black" : "white");
  const [showPgnImport, setShowPgnImport] = useState(false);
  const [pgnImport, setPgnImport] = useState("");
  const [treeMoves, setTreeMoves] = useState<PlayedMoveItem[]>(solution);
  const [pathIds, setPathIds] = useState<string[]>(solution.map(move => move.moveId));
  const treeById = useMemo(() => new Map(treeMoves.map(move => [move.moveId, move])), [treeMoves]);
  const playedMoves = useMemo(() => pathIds.flatMap(id => {
    const move = treeById.get(id);
    return move ? [move] : [];
  }), [pathIds, treeById]);
  const [selectedMoveIndex, setSelectedMoveIndex] = useState<number>(-1);
  const [analysisStarted, setAnalysisStarted] = useState(true);
  const { focused } = useAnalysisFocus();
  const canReview = !puzzleId && playedMoves.length > 0;
  const analysisActive = !canReview || analysisStarted || focused;
  const openingMoves = useMemo(() => playedMoves.slice(0, selectedMoveIndex + 1).map(move => move.move_uci), [playedMoves, selectedMoveIndex]);
  const opening = useOpeningName(openingMoves, !initialFenParam || initialFenParam === START_FEN);
  const [positionRevision, setPositionRevision] = useState(0);
  const moveSequence = useRef(0);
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
    evalPlacement,
    setEvalPlacement,
    loaderAnimation,
    setLoaderAnimation,
  } = useEngineSettings(true, Boolean(puzzleId));

  const explanationRequestRef = useRef(0);
  const classificationRequestRef = useRef(0);
  const classificationQueueRef = useRef<Promise<void>>(Promise.resolve());
  const classificationEngineRef = useRef<StockfishEngine | null>(null);
  useEffect(() => () => {
    classificationRequestRef.current++;
    classificationEngineRef.current?.terminate();
    classificationEngineRef.current = null;
  }, []);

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
  const gameResult = useMemo(() => {
    if (!activeMove) return undefined;
    try {
      const game = new Chess(initialFenParam || START_FEN);
      for (const move of playedMoves.slice(0, selectedMoveIndex + 1)) game.move(move.move_san);
      if (game.isCheckmate()) return game.turn() === "w" ? "0-1" : "1-0";
      if (game.isDraw()) return "1/2-1/2";
    } catch {}
    return undefined;
  }, [activeMove, initialFenParam, playedMoves, selectedMoveIndex]);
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
    return activeMove?.classificationStatus === "completed"
      ? activeMove.classification
      : undefined;
  }, [activeMove]);

  const activeBadgeSquare = useMemo(() => {
    return activeMove?.classificationStatus === "completed" ? activeMove?.toSquare : undefined;
  }, [activeMove]);

  const activeLastMoveColor = useMemo(() => {
    if (!activeClassification) return undefined;
    return LAST_MOVE_TINT[String(activeClassification).toUpperCase()];
  }, [activeClassification]);

  // Live Stockfish analysis hook runs on the active board position
  const { lines, depth, snapshot: analyzedSnapshot } = useLiveAnalysis(
    analysisOn && analysisActive ? positionSnapshot : null
  );

  const classifyManualMove = useCallback(async (move: PlayedMoveItem, moveIndex: number, requestId: number, historyUci: string[]) => {
    if (requestId !== classificationRequestRef.current) return;
    if (!classificationEngineRef.current) {
      classificationEngineRef.current = new StockfishEngine("lite", 16);
    }
    const engine = classificationEngineRef.current;

    // Mark as analyzing immediately when engine work begins
    setTreeMoves((prev) => prev.map((item) =>
      item.moveId === move.moveId
        ? { ...item, classificationStatus: "analyzing" }
        : item
    ));

    try {
      const before = await analyzePlayedPosition(engine, move.beforeFen, move.move_uci, 2, {
        movetimeMs: Math.max(1200, movetimeMs),
        multipv: Math.max(3, multipv),
        isStale: () => requestId !== classificationRequestRef.current,
      });
      if (requestId !== classificationRequestRef.current) return;
      const after = await analyzePosition(engine, move.afterFen, {
        movetimeMs: Math.max(1200, movetimeMs),
        multipv: Math.max(3, multipv),
        isStale: () => requestId !== classificationRequestRef.current,
      });
      if (requestId !== classificationRequestRef.current) return;

      const evidence: MoveEvidence = {
        index: moveIndex,
        turn: move.beforeFen.split(" ")[1] === "b" ? "b" : "w",
        san: move.move_san,
        uci: move.move_uci,
        fen_before: move.beforeFen,
        fen_after: move.afterFen,
        eval_before: toPositionEvalEvidence({ ...before, stage: 2 }),
        eval_after: toPositionEvalEvidence({ ...after, stage: 2 }),
        stage: 2,
        history_uci: historyUci,
      };
      const result = await analyzeEvidenceMove(evidence, "intermediate", false);
      if (requestId !== classificationRequestRef.current) return;

      setTreeMoves((prev) => prev.map((item) =>
        item.moveId === move.moveId
          ? {
              ...item,
              classification: result.classification,
              classificationStatus: "completed",
              finalEvidence: evidence,
              eval_before: result.eval_before,
              eval_after: result.eval_after,
              eval_delta: result.eval_delta,
              best_move: result.best_move,
              best_move_explanation: result.classification_reason,
              continuation: evidence.eval_before.pv,
              position_delta: result.position_delta,
              concepts_matched: result.concepts_matched,
              reasoning_chain: result.reasoning_chain,
              explanation: result.explanation,
              lesson: result.lesson,
              explanation_source: result.explanation_source,
            }
          : item
      ));
    } catch {
      if (requestId !== classificationRequestRef.current) return;
      setTreeMoves((prev) => prev.map((item) =>
        item.moveId === move.moveId
          ? { ...item, classificationStatus: "failed" }
          : item
      ));
    }
  }, [movetimeMs, multipv]);

  // Automatically classify unanalyzed puzzle solution moves when viewed so Coach Explain works
  useEffect(() => {
    if (!activeMove || activeMove.classificationStatus || activeMove.finalEvidence) return;
    const moveIndex = selectedMoveIndex;
    const requestId = classificationRequestRef.current;
    const historyUci = playedMoves.slice(0, moveIndex).map((m) => m.move_uci);
    setTreeMoves((prev) => prev.map((item) =>
      item.moveId === activeMove.moveId ? { ...item, classificationStatus: "pending" } : item
    ));
    classificationQueueRef.current = classificationQueueRef.current.then(() =>
      classifyManualMove(activeMove, moveIndex, requestId, historyUci)
    );
  }, [activeMove, selectedMoveIndex, playedMoves, classifyManualMove]);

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

          const moveUci = sourceSquare + targetSquare + (move.promotion || "");

          const moveObj = createPlayedMove(move, `move-${++moveSequence.current}`,
            playedMoves[selectedMoveIndexRef.current]?.moveId ?? null, linesToEvidence(lines, depth), "pending");

          const selectedIndex = selectedMoveIndexRef.current;
          const baseHistory = playedMoves.slice(0, selectedIndex + 1);
          const newIndex = baseHistory.length;
          const existing = treeMoves.find(item => item.parentId === moveObj.parentId && item.move_uci === moveUci);
          const nextMove = existing || moveObj;
          const nextIds = [...baseHistory.map(item => item.moveId), nextMove.moveId];
          // Keep existing descendants available when replaying an existing branch.
          let child = treeMoves.find(item => item.parentId === nextMove.moveId);
          while (child) {
            nextIds.push(child.moveId);
            child = treeMoves.find(item => item.parentId === child!.moveId);
          }
          setPathIds(nextIds);
          selectedMoveIndexRef.current = newIndex;
          setSelectedMoveIndex(newIndex);
          if (!existing) {
            setTreeMoves(prev => [...prev, moveObj]);
            const requestId = classificationRequestRef.current;
            const historyUci = baseHistory.map(m => m.move_uci);
            classificationQueueRef.current = classificationQueueRef.current.then(() =>
              classifyManualMove(moveObj, newIndex, requestId, historyUci)
            );
          }

          return true;
        }
      } catch {
        return false;
      }
      return false;
    },
    [lines, depth, playedMoves, treeMoves, classifyManualMove, positionRevision]
  );

  const handleReset = () => {
    classificationRequestRef.current++;
    classificationEngineRef.current?.stop();
    activeFenRef.current = initialFenParam || START_FEN;
    setPositionRevision((revision) => revision + 1);
    setTreeMoves(solution);
    setPathIds(solution.map(move => move.moveId));
    explanationRequestRef.current++;
    selectedMoveIndexRef.current = -1;
    setSelectedMoveIndex(-1);
  };

  const handleTakeBack = useCallback(() => {
    if (playedMoves.length === 0) return;
    if (selectedMoveIndex < 0) return;
    const targetIdx = selectedMoveIndex;
    const nextMoves = playedMoves.slice(0, targetIdx);
    const nextFen = nextMoves.length > 0
      ? nextMoves[nextMoves.length - 1].afterFen
      : (initialFenParam || START_FEN);
    activeFenRef.current = nextFen;
    setPositionRevision((revision) => revision + 1);
    // Taking back a move keeps its variation available in the tree.
    selectedMoveIndexRef.current = nextMoves.length - 1;
    setSelectedMoveIndex(nextMoves.length - 1);
  }, [playedMoves, selectedMoveIndex, initialFenParam]);

  const handleSelectMove = useCallback(
    (idx: number) => {
      if (idx >= 0 && idx < playedMoves.length) {
        const m = playedMoves[idx];
        activeFenRef.current = m.afterFen;
        setPositionRevision((revision) => revision + 1);
        selectedMoveIndexRef.current = idx;
        setSelectedMoveIndex(idx);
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
      selectedMoveIndexRef.current = -1;
      setSelectedMoveIndex(-1);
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
    selectedMoveIndexRef.current = -1;
    setSelectedMoveIndex(-1);
  }, [initialFenParam]);

  const selectTreeMove = useCallback((id: string | null) => {
    const ids: string[] = [];
    let cursor = id ? treeById.get(id) : undefined;
    while (cursor) {
      ids.unshift(cursor.moveId);
      cursor = cursor.parentId ? treeById.get(cursor.parentId) : undefined;
    }
    const index = ids.length - 1;
    let child = treeMoves.find(move => move.parentId === id);
    while (child) {
      ids.push(child.moveId);
      child = treeMoves.find(move => move.parentId === child!.moveId);
    }
    setPathIds(ids);
    const target = id ? treeById.get(id) : undefined;
    activeFenRef.current = target?.afterFen || initialFenParam || START_FEN;
    selectedMoveIndexRef.current = index;
    setSelectedMoveIndex(index);
    setPositionRevision(revision => revision + 1);
  }, [treeById, treeMoves, initialFenParam]);

  const handleLast = useCallback(() => {
    if (playedMoves.length > 0) {
      handleSelectMove(playedMoves.length - 1);
    }
  }, [playedMoves.length, handleSelectMove]);

  // Keyboard navigation with ArrowLeft / ArrowRight / Home / End / f
  useEffect(() => {
    if (!analysisActive) return;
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
  }, [analysisActive, handlePrev, handleNext, handleFirst, handleLast]);

  const toggleOrientation = () => {
    setBoardOrientation((prev) => (prev === "white" ? "black" : "white"));
  };

  // Best eval for EvalBar
  const currentEvalVal = useMemo(() => {
    if (lines.length === 0) return activeMove?.classificationStatus === "completed" ? activeMove.eval_after : 0;
    const top = lines[0];
    if (top.mate !== null && top.mate !== 0) {
      return top.mate > 0 ? 999.0 : -999.0;
    }
    return (top.cp ?? 0) / 100.0;
  }, [lines, activeMove]);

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
      explanation: "Make a move on the board to review it with the coach.",
      lesson: "Control the center, develop knights and bishops, and ensure king safety.",
      explanation_source: "template",
    };
    return base;
  }, [activeMove, lines, currentEvalVal]);

  // On-demand AI move explanation using grounded pre-move position
  const handleExplain = async () => {
    if (!activeMove || activeMove.classificationStatus !== "completed" || !activeMove.finalEvidence) return;
    const state = activeMove.explanationState;
    if (state === "loading" || state === "completed") return;
    const moveId = activeMove.moveId;
    const requestId = explanationRequestRef.current;
    setTreeMoves((prev) => prev.map((item) =>
      item.moveId === moveId ? { ...item, explanationState: "loading" } : item
    ));
    try {
      const res = await explainEvidenceMove(activeMove.finalEvidence, "intermediate", undefined, "gemini", undefined, activeMove.classification);
      if (requestId !== explanationRequestRef.current) return;
      if (res && res.explanation) {
        setTreeMoves((prev) => {
          const next = [...prev];
          const idx = next.findIndex((item) => item.moveId === moveId);
          if (idx >= 0) {
            next[idx] = {
              ...next[idx],
              ...withMoveExplanation(next[idx], res),
              explanationState: "completed",
            };
          }
          return next;
        });
      } else {
        setTreeMoves((prev) => prev.map((item) =>
          item.moveId === moveId ? { ...item, explanationState: "error" } : item
        ));
      }
    } catch (err) {
      console.warn("Explain move failed:", err);
      if (requestId !== explanationRequestRef.current) return;
      setTreeMoves((prev) => prev.map((item) =>
        item.moveId === moveId ? { ...item, explanationState: "error" } : item
      ));
    }
  };

  const reportFens = useMemo(() => playedMoves.map(move => move.beforeFen), [playedMoves]);
  const reportPgn = useMemo(() => {
    if (!playedMoves.length) return "";
    try {
      const game = new Chess(initialFenParam || START_FEN);
      playedMoves.forEach(move => game.move(move.move_san));
      return game.pgn();
    } catch { return ""; }
  }, [playedMoves, initialFenParam]);

  return (
    <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 lg:px-4 lg:py-2 max-w-7xl lg:max-w-[1440px] mx-auto w-full gap-3 lg:gap-2">
      <AnalysisHeader title={puzzleId ? "Puzzle Analysis" : "Analysis"}
        showControls={analysisActive} onSettings={() => setShowSettings(true)} onFlipBoard={toggleOrientation} />
      {puzzleId && <div className="flex items-center justify-between text-sm px-2"><span className="text-[#a5ce76]">Puzzle completed</span><Link href="/puzzles" className="text-[#d4b184] hover:underline">Return to puzzles</Link></div>}

      {showPgnImport && (
        <div
          className="fixed inset-0 z-[70] bg-black/60 backdrop-blur-sm flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="pgn-import-title"
          onClick={() => setShowPgnImport(false)}
          onKeyDown={(e) => { if (e.key === "Escape") setShowPgnImport(false); }}
        >
          <div className="w-full max-w-xl rounded-2xl border border-[#363430] bg-[#262522] p-5 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between gap-3">
              <h2 id="pgn-import-title" className="text-lg font-bold text-white">Import PGN</h2>
              <button type="button" onClick={() => setShowPgnImport(false)} className="size-11 -mr-2 flex items-center justify-center rounded-xl text-[#aaa79f] hover:text-white hover:bg-[#363430] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]" aria-label="Close">
                ×
              </button>
            </div>
            <label htmlFor="pgn-import-input" className="sr-only">PGN text</label>
            <textarea
              id="pgn-import-input"
              value={pgnImport}
              onChange={(event) => setPgnImport(event.target.value)}
              rows={10}
              placeholder="[Event ...]&#10;[White ...]&#10;&#10;1. e4 e5 2. Nf3 Nc6"
              className="mt-4 w-full rounded-xl border border-[#484541] bg-[#1b1a17] px-3.5 py-3 text-xs font-mono text-white placeholder:text-[#9e9b94] outline-none focus:border-[#81b64c]"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button type="button" onClick={() => setShowPgnImport(false)} className="min-h-[44px] px-4 py-2.5 rounded-xl border border-[#484541] text-sm font-bold text-[#d1cec7] hover:bg-[#302e2a]">
                Cancel
              </button>
              <button
                type="button"
                disabled={!pgnImport.trim()}
                onClick={() => {
                  const id = `pgn-${Date.now()}`;
                  sessionStorage.setItem("analysis_meta", JSON.stringify({
                    pgn: pgnImport,
                    gameId: id,
                    useLlm: true,
                    userProvider: "gemini",
                    isFast: true,
                  }));
                  sessionStorage.removeItem("current_game_analysis");
                  setShowPgnImport(false);
                  router.push(`/analyse/${id}`);
                }}
                className="min-h-[44px] px-4 py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 text-sm font-bold text-[#1d2817]"
              >
                Open Game
              </button>
            </div>
          </div>
        </div>
      )}

      <AnalysisWorkspace
        review={canReview ? { started: analysisStarted, onChange: setAnalysisStarted } : undefined}
        evalPlacement={evalPlacement}
        report={!puzzleId && playedMoves.length > 0 && <GameReviewCard moves={playedMoves} fens={reportFens} favourite={reportPgn ? {
          id: favouritePgnId(reportPgn), pgn: reportPgn, white: { username: "White" }, black: { username: "Black" }, savedAt: 0,
        } : undefined} />}
        coach={<ExplanationPanel
          analysis={activeMove?.classificationStatus === "completed" ? activeAnalysis : null}
          onDebug={activeMove?.finalEvidence ? async () => (await explainEvidenceMove(activeMove.finalEvidence!, "intermediate", undefined, "gemini", undefined, activeMove.classification, true)).debug : undefined}
          onExplain={activeMove?.classificationStatus === "completed" ? handleExplain : undefined}
          explainState={activeMove?.explanationState}
          emptyText={activeMove ? (activeMove.classificationStatus === "failed" ? "Move analysis failed" : activeMove.classificationStatus ? "Analyzing move…" : "Solution move") : "Explore moves freely on the board"}
          fen={activeFen}
          liveMate={lines[0]?.mate}
        />}
        board={<>
          <AnalysisPlayerRow color={boardOrientation === "white" ? "black" : "white"} />
          <div className="analysis-eval-top">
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

          <div className="analysis-board-row w-full flex items-stretch gap-2">
            <div className="analysis-eval-side shrink-0">
              <EvalBar
                orientation="vertical"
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
            <div className="flex-1 min-w-0">
              <ChessBoard
                id="analysis-board"
                position={activeFen}
                gameResult={gameResult}
                boardOrientation={boardOrientation}
                onPieceDrop={handlePieceDrop}
                lastMove={activeLastMove}
                lastMoveColor={activeLastMoveColor}
                classification={activeClassification}
                badgeSquare={activeBadgeSquare}
                isAnalyzing={
                  activeMove?.classificationStatus === "analyzing" ||
                  activeMove?.classificationStatus === "pending"
                }
                analyzingSquare={activeMove?.toSquare}
                loaderAnimation={loaderAnimation}
                bestMoveArrow={bestMoveArrow}
                bestMoveSan={lines[0]?.sans?.[0]}
                mode={analysisActive ? "interactive" : "review"}
              />
            </div>
          </div>

          <AnalysisPlayerRow color={boardOrientation} />
          {analysisActive && <MoveNavigation
              onPrev={handlePrev}
              onNext={handleNext}
              canPrev={selectedMoveIndex >= 0}
              canNext={selectedMoveIndex < playedMoves.length - 1}
            />}
        </>}
        tools={<>
          <div className="w-full">
            <AnalysisLines
              fen={activeFen}
              lines={lines}
              depth={depth}
              multipv={multipv}
              enabled={analysisOn}
              waiting={false}
            />
          </div>

          <div className="w-full">
            <MoveTree
              openingName={opening?.name}
              nodes={treeMoves.map(move => ({ id: move.moveId, parentId: move.parentId, san: move.move_san, beforeFen: move.beforeFen, classification: move.classification, status: move.classificationStatus }))}
              activeId={activeMove?.moveId || null}
              onSelect={selectTreeMove}
            />
          </div>
        </>}
      />

      <SettingsSheet
        open={showSettings}
        onClose={() => setShowSettings(false)}
        onFlipBoard={toggleOrientation}
        actions={[
          { label: "Re-analyze position", onClick: () => {
            setAnalysisOn(true);
            setPositionRevision(revision => revision + 1);
          } },
          { label: "Import PGN", onClick: () => setShowPgnImport(true) },
          { label: "Take back", onClick: handleTakeBack, disabled: selectedMoveIndex < 0 },
          { label: "Reset board", onClick: handleReset, disabled: playedMoves.length === 0 },
        ]}
        useLlm={useLlm}
        onToggleLlm={setUseLlm}
        multipv={multipv}
        onMultipvChange={setMultipv}
        movetimeMs={movetimeMs}
        onMovetimeChange={setMovetimeMs}
        analysisOn={analysisOn}
        onAnalysisOnChange={setAnalysisOn}
        evalPlacement={evalPlacement}
        onEvalPlacementChange={setEvalPlacement}
        loaderAnimation={loaderAnimation}
        onLoaderAnimationChange={setLoaderAnimation}
      />
    </div>
  );
}
