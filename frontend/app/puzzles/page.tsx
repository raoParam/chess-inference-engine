"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Chess } from "chess.js";
import NavigationShell from "@/components/NavigationShell";
import ChessBoard from "@/components/ChessBoard";
import EvalBar from "@/components/EvalBar";
import AnalysisLines from "@/components/AnalysisLines";
import { AnalysisHeader, AnalysisWorkspace, MoveNavigation } from "@/components/AnalysisWorkspace";
import MoveTree, { type MoveTreeNode } from "@/components/MoveTree";
import { useChessCom } from "@/lib/ChessComContext";
import { useLiveAnalysis } from "@/lib/useLiveAnalysis";
import {
  fetchDailyPuzzle,
  formatPuzzleTheme,
  loadPuzzleProgress,
  reconstructDailyPuzzle,
  savePuzzleProgress,
  type PuzzleProgress,
  type ReconstructedPuzzle,
} from "@/lib/puzzles/dailyPuzzle";
import { recordLearningActivity } from "@/lib/streak/learningStreak";

type ReviewNode = MoveTreeNode & {
  fen: string;
  from: string;
  to: string;
  uci: string;
};

export default function DailyPuzzlePage(): React.JSX.Element {
  const { username } = useChessCom();
  const [puzzle, setPuzzle] = useState<ReconstructedPuzzle | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [fen, setFen] = useState("start");
  const [lastMove, setLastMove] = useState<{ from: string; to: string } | undefined>(undefined);
  const [stepIndex, setStepIndex] = useState(0);
  const [hintLevel, setHintLevel] = useState<0 | 1 | 2>(0);
  const [analyzeMode, setAnalyzeMode] = useState(false);
  const [feedback, setFeedback] = useState<{ kind: "info" | "error" | "success"; text: string } | null>(null);
  const [progress, setProgress] = useState<PuzzleProgress | null>(null);
  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");
  const [attempt, setAttempt] = useState(0);
  const [variations, setVariations] = useState<ReviewNode[]>([]);
  const [reviewSelection, setReviewSelection] = useState<string | null | undefined>(undefined);
  const preferredChildren = useRef(new Map<string | null, string>());
  const completed = Boolean(puzzle && stepIndex >= puzzle.solution.length);
  const solutionNodes = useMemo<ReviewNode[]>(() => {
    if (!puzzle || !completed) return [];
    const board = new Chess(puzzle.initialFen);
    const nodes: ReviewNode[] = [];
    for (const uci of puzzle.solution) {
      try {
        const beforeFen = board.fen();
        const mv = board.move(uci);
        nodes.push({
          id: `solution-${nodes.length}`,
          parentId: nodes.at(-1)?.id ?? null,
          san: mv.san, beforeFen, fen: board.fen(), from: mv.from, to: mv.to, uci,
        });
      } catch { break; }
    }
    return nodes;
  }, [puzzle, completed]);
  const reviewNodes = useMemo(() => [...solutionNodes, ...variations], [solutionNodes, variations]);
  const activeReviewId = reviewSelection === undefined ? solutionNodes.at(-1)?.id ?? null : reviewSelection;
  const activeNode = reviewNodes.find((node) => node.id === activeReviewId);
  const nextNode = reviewNodes.find((node) => node.parentId === activeReviewId &&
    node.id === preferredChildren.current.get(activeReviewId)) ??
    reviewNodes.find((node) => node.parentId === activeReviewId);

  const selectReviewNode = useCallback((id: string | null) => {
    if (!puzzle || !completed) return;
    const node = reviewNodes.find((candidate) => candidate.id === id);
    if (id !== null && !node) return;
    if (node) preferredChildren.current.set(node.parentId, node.id);
    setReviewSelection(id);
    setFen(node?.fen ?? puzzle.initialFen);
    setLastMove(node ? { from: node.from, to: node.to } : puzzle.initialLastMove);
  }, [puzzle, completed, reviewNodes]);

  useEffect(() => {
    if (!completed) return;
    const onKey = (event: KeyboardEvent) => {
      const target = event.target;
      if (target instanceof HTMLElement && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName))) return;
      if (event.key === "ArrowLeft" && activeNode) {
        event.preventDefault();
        selectReviewNode(activeNode.parentId);
      } else if (event.key === "ArrowRight" && nextNode) {
        event.preventDefault();
        selectReviewNode(nextNode.id);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [completed, activeNode, nextNode, selectReviewNode]);

  const opponentTimerRef = useRef<number | null>(null);

  const clearTimers = () => {
    if (opponentTimerRef.current !== null) {
      window.clearTimeout(opponentTimerRef.current);
      opponentTimerRef.current = null;
    }
  };

  const loadPuzzle = useCallback(async (force = false) => {
    clearTimers();
    setLoading(true);
    setError(null);
    setAnalyzeMode(false);
    setAttempt((value) => value + 1);
    setVariations([]);
    setReviewSelection(undefined);
    preferredChildren.current.clear();
    try {
      const data = await fetchDailyPuzzle(force);
      const parsed = reconstructDailyPuzzle(data);
      const saved = loadPuzzleProgress(parsed.id, username);
      setPuzzle(parsed);
      setFen(parsed.initialFen);
      setLastMove(parsed.initialLastMove);
      setBoardOrientation(parsed.playerColor);
      setStepIndex(0);
      setHintLevel(0);
      setProgress(saved);
      setFeedback({
        kind: "info",
        text: `${parsed.playerColor === "white" ? "White" : "Black"} to move — find the best continuation.`,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load today's puzzle.");
    } finally {
      setLoading(false);
    }
  }, [username]);

  useEffect(() => {
    const id = requestAnimationFrame(() => {
      void loadPuzzle(false);
    });
    return () => {
      cancelAnimationFrame(id);
      clearTimers();
    };
  }, [loadPuzzle]);

  const updateProgress = useCallback(
    (patch: Partial<PuzzleProgress>) => {
      setProgress((prev) => {
        if (!prev) return prev;
        const next = { ...prev, ...patch };
        savePuzzleProgress(next, username);
        return next;
      });
    },
    [username]
  );

  const handleRetry = () => {
    if (!puzzle) return;
    clearTimers();
    setAnalyzeMode(false);
    setAttempt((value) => value + 1);
    setVariations([]);
    setReviewSelection(undefined);
    preferredChildren.current.clear();
    setFen(puzzle.initialFen);
    setLastMove(puzzle.initialLastMove);
    setStepIndex(0);
    setHintLevel(0);
    setFeedback({
      kind: "info",
      text: `${puzzle.playerColor === "white" ? "White" : "Black"} to move — find the best continuation.`,
    });
  };

  const handleHint = () => {
    if (!puzzle || stepIndex >= puzzle.solution.length || analyzeMode) return;
    const expectedUci = puzzle.solution[stepIndex];
    const nextHint = hintLevel === 0 ? 1 : 2;
    setHintLevel(nextHint);
    updateProgress({
      usedHint: true,
      status: progress?.status === "solved" ? "solved" : "assisted",
    });

    if (nextHint === 1) {
      setFeedback({
        kind: "info",
        text: `Hint: Look at the piece on ${expectedUci.slice(0, 2)}.`,
      });
    } else {
      try {
        const chess = new Chess(fen);
        const mv = chess.move({
          from: expectedUci.slice(0, 2),
          to: expectedUci.slice(2, 4),
          promotion: expectedUci.length > 4 ? (expectedUci[4] as "q" | "r" | "b" | "n") : undefined,
        });
        setFeedback({
          kind: "info",
          text: `Hint: Play ${mv?.san || expectedUci}.`,
        });
      } catch {
        setFeedback({ kind: "info", text: `Hint: Play ${expectedUci}.` });
      }
    }
  };

  const handleRevealSolution = () => {
    if (!puzzle) return;
    clearTimers();
    setAnalyzeMode(false);
    const chess = new Chess(puzzle.initialFen);
    let last: { from: string; to: string } | undefined = puzzle.initialLastMove;
    const sans: string[] = [];
    for (const uci of puzzle.solution) {
      try {
        const mv = chess.move({
          from: uci.slice(0, 2),
          to: uci.slice(2, 4),
          promotion: uci.length > 4 ? (uci[4] as "q" | "r" | "b" | "n") : undefined,
        });
        if (!mv) break;
        sans.push(mv.san);
        last = { from: mv.from, to: mv.to };
      } catch {
        break;
      }
    }
    setFen(chess.fen());
    setLastMove(last);
    setStepIndex(puzzle.solution.length);
    setHintLevel(0);
    updateProgress({
      revealedSolution: true,
      status: progress?.status === "solved" ? "solved" : "assisted",
    });
    setFeedback({
      kind: "info",
      text: `Solution: ${sans.join(" → ")}`,
    });
  };

  const handlePieceDrop = useCallback(
    (sourceSquare: string, targetSquare: string, promotion?: "q" | "r" | "b" | "n"): boolean => {
      if (!puzzle) return false;

      if (analyzeMode) {
        try {
          const chess = new Chess(fen);
          const mv = chess.move({ from: sourceSquare, to: targetSquare, promotion });
          if (!mv) return false;
          const uci = mv.from + mv.to + (mv.promotion || "");
          const existing = reviewNodes.find((node) => node.parentId === activeReviewId && node.uci === uci);
          const node: ReviewNode = existing ?? {
            id: `variation-${variations.length}`,
            parentId: activeReviewId,
            san: mv.san, beforeFen: fen, fen: chess.fen(), from: mv.from, to: mv.to, uci,
          };
          if (!existing) setVariations((previous) => [...previous, node]);
          preferredChildren.current.set(activeReviewId, node.id);
          setReviewSelection(node.id);
          setFen(chess.fen());
          setLastMove({ from: mv.from, to: mv.to });
          return true;
        } catch {
          return false;
        }
      }

      if (stepIndex >= puzzle.solution.length) return false;
      const expectedUci = puzzle.solution[stepIndex];

      try {
        const chess = new Chess(fen);
        if (chess.turn() !== (puzzle.playerColor === "white" ? "w" : "b")) return false;
        const mv = chess.move({ from: sourceSquare, to: targetSquare, promotion });
        if (!mv) return false;

        const playedUci = mv.from + mv.to + (mv.promotion || "");
        if (playedUci !== expectedUci) {
          updateProgress({
            mistakes: (progress?.mistakes || 0) + 1,
            status:
              progress?.status === "solved" || progress?.status === "assisted"
                ? progress.status
                : "attempted",
          });
          setFeedback({
            kind: "error",
            text: `${mv.san} is not the best move. Try again!`,
          });
          return false;
        }

        const afterPlayerFen = chess.fen();
        setFen(afterPlayerFen);
        setLastMove({ from: mv.from, to: mv.to });
        setHintLevel(0);

        const nextStep = stepIndex + 1;
        if (nextStep >= puzzle.solution.length) {
          setStepIndex(nextStep);
          const wasAssisted = Boolean(progress?.revealedSolution);
          const finalStatus = wasAssisted ? "assisted" : "solved";
          updateProgress({ status: finalStatus });
          if (!wasAssisted) {
            void recordLearningActivity("daily_puzzle", puzzle.id, username);
          }
          setFeedback({
            kind: "success",
            text: wasAssisted
              ? "Puzzle completed (assisted)."
              : "Puzzle solved! Great tactical vision.",
          });
          return true;
        }

        setStepIndex(nextStep);
        setFeedback({ kind: "info", text: "Good move! Keep going…" });

        const replyUci = puzzle.solution[nextStep];
        opponentTimerRef.current = window.setTimeout(() => {
          opponentTimerRef.current = null;
          try {
            const replyBoard = new Chess(afterPlayerFen);
            const replyMv = replyBoard.move({
              from: replyUci.slice(0, 2),
              to: replyUci.slice(2, 4),
              promotion: replyUci.length > 4 ? (replyUci[4] as "q" | "r" | "b" | "n") : undefined,
            });
            if (replyMv) {
              setFen(replyBoard.fen());
              setLastMove({ from: replyMv.from, to: replyMv.to });
              setStepIndex(nextStep + 1);
            }
          } catch {}
        }, 280);

        return true;
      } catch {
        return false;
      }
    },
    [fen, puzzle, stepIndex, progress, updateProgress, analyzeMode, username, reviewNodes, activeReviewId, variations.length]
  );

  const { lines: liveLines, depth: liveDepth } = useLiveAnalysis(fen, {
    enabled: analyzeMode,
    multipv: 3,
    movetimeMs: 2000,
  });

  const liveLine = liveLines[0];
  const liveEval = liveLine
    ? liveLine.mate
      ? Math.sign(liveLine.mate) * (999 - Math.abs(liveLine.mate))
      : (liveLine.cp ?? 0) / 100
    : 0;

  const bestMoveArrow = useMemo(() => {
    if (!analyzeMode || !liveLine?.pv?.[0] || liveLine.pv[0].length < 4) return null;
    return { from: liveLine.pv[0].slice(0, 2), to: liveLine.pv[0].slice(2, 4) };
  }, [analyzeMode, liveLine]);

  const hintArrows = useMemo<Array<[string, string, string]>>(() => {
    if (analyzeMode || !puzzle || hintLevel < 2 || stepIndex >= puzzle.solution.length) return [];
    const uci = puzzle.solution[stepIndex];
    return [[uci.slice(0, 2), uci.slice(2, 4), "#81b64c"]];
  }, [analyzeMode, puzzle, hintLevel, stepIndex]);

  return (
    <NavigationShell>
      <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 lg:px-4 lg:py-2 max-w-7xl lg:max-w-[1440px] mx-auto w-full gap-3 lg:gap-2">
        <AnalysisHeader
          title="Daily Puzzle"
          onFlipBoard={() => setBoardOrientation((o) => (o === "white" ? "black" : "white"))}
        />

        {loading ? (
          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-8 text-center text-sm text-[#a8a6a2]">
            Loading today&apos;s puzzle from Lichess…
          </div>
        ) : error || !puzzle ? (
          <div className="rounded-2xl border border-red-500/30 bg-red-950/25 p-6 text-center flex flex-col items-center gap-3">
            <p className="text-sm text-red-200">{error || "Today's puzzle is unavailable."}</p>
            <button
              type="button"
              onClick={() => void loadPuzzle(true)}
              className="rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-4 py-2 text-xs font-bold text-white"
            >
              Retry
            </button>
          </div>
        ) : (
          <AnalysisWorkspace
            board={<>
              {analyzeMode && (
                <div className="analysis-eval-top">
                  <EvalBar
                    orientation="horizontal"
                    boardOrientation={boardOrientation}
                    evaluation={liveEval}
                    fen={fen}
                    liveMate={liveLine?.mate}
                    continuation={liveLine?.pv}
                  />
                </div>
              )}
              <div className="analysis-board-row w-full flex items-stretch gap-2">
                {analyzeMode && (
                  <div className="analysis-eval-side shrink-0">
                    <EvalBar
                      orientation="vertical"
                      boardOrientation={boardOrientation}
                      evaluation={liveEval}
                      fen={fen}
                      liveMate={liveLine?.mate}
                      continuation={liveLine?.pv}
                    />
                  </div>
                )}
                <div className="flex-1 min-w-0">
                  <ChessBoard
                    id="daily-puzzle-board"
                    position={fen}
                    lastMove={lastMove}
                    boardOrientation={boardOrientation}
                    onPieceDrop={handlePieceDrop}
                    arrows={hintArrows}
                    bestMoveArrow={bestMoveArrow}
                    classification={!analyzeMode && completed && activeReviewId === solutionNodes.at(-1)?.id ? (progress?.status === "solved" ? "BEST" : "GOOD") : undefined}
                    badgeSquare={!analyzeMode && completed ? lastMove?.to : undefined}
                    mode={completed && !analyzeMode ? "review" : "interactive"}
                    premoveColor={!completed ? puzzle.playerColor : undefined}
                    premoveResetKey={attempt}
                  />
                </div>
              </div>
              {completed && (
                <MoveNavigation
                  onPrev={() => activeNode && selectReviewNode(activeNode.parentId)}
                  onNext={() => nextNode && selectReviewNode(nextNode.id)}
                  canPrev={Boolean(activeNode)}
                  canNext={Boolean(nextNode)}
                />
              )}
            </>}
            tools={
              <div className="flex flex-col gap-3 w-full">
                <div className="rounded-2xl border border-[#363430] bg-[#262522] p-4 sm:p-5 flex flex-col gap-4 w-full">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <h2 className="text-base font-bold text-white">Lichess Daily Puzzle</h2>
                        <span className="rounded-md bg-[#1b1a17] border border-[#363430] px-2 py-0.5 text-xs font-mono font-bold text-[#a5ce76]">
                          {puzzle.rating}
                        </span>
                      </div>
                      <p className="text-xs text-[#9e9b94] mt-1">
                        {completed || progress?.status === "solved" || progress?.status === "assisted"
                          ? puzzle.themes.slice(0, 4).map(formatPuzzleTheme).join(" · ") || "Tactical puzzle"
                          : `${puzzle.playerColor === "white" ? "White" : "Black"} to move`}
                      </p>
                    </div>
                    {progress && progress.status !== "unattempted" && (
                      <span
                        className={`text-[11px] font-bold uppercase px-2 py-0.5 rounded-md ${
                          progress.status === "solved"
                            ? "bg-[#81b64c]/20 text-[#a5ce76]"
                            : progress.status === "assisted"
                              ? "bg-[#d4b184]/20 text-[#d4b184]"
                              : "bg-[#363430] text-[#d1cec7]"
                        }`}
                      >
                        {progress.status}
                      </span>
                    )}
                  </div>

                  {feedback && (
                    <div
                      role="status"
                      className={`rounded-xl border px-3.5 py-3 text-xs font-semibold ${
                        feedback.kind === "success"
                          ? "border-[#81b64c]/40 bg-[#81b64c]/15 text-[#c8eba9]"
                          : feedback.kind === "error"
                            ? "border-red-500/35 bg-red-950/30 text-red-200"
                            : "border-[#363430] bg-[#1b1a17] text-[#e0deda]"
                      }`}
                    >
                      {feedback.text}
                    </div>
                  )}

                  <div className="grid grid-cols-3 gap-2">
                    <button
                      type="button"
                      onClick={handleHint}
                      disabled={completed || analyzeMode}
                      className="py-2.5 rounded-xl border border-[#363430] bg-[#1b1a17] hover:bg-[#302e2a] disabled:opacity-45 text-xs font-bold text-[#e0deda]"
                    >
                      {hintLevel === 0 ? "Hint" : "Show Move"}
                    </button>
                    <button
                      type="button"
                      onClick={handleRevealSolution}
                      disabled={completed || analyzeMode}
                      className="py-2.5 rounded-xl border border-[#363430] bg-[#1b1a17] hover:bg-[#302e2a] disabled:opacity-45 text-xs font-bold text-[#d4b184]"
                    >
                      Solution
                    </button>
                    <button
                      type="button"
                      onClick={handleRetry}
                      className="py-2.5 rounded-xl border border-[#81b64c]/40 bg-[#81b64c]/15 hover:bg-[#81b64c]/25 text-xs font-bold text-[#a5ce76]"
                    >
                      Retry
                    </button>
                  </div>

                  {completed && (
                    <button
                      type="button"
                      onClick={() => setAnalyzeMode((v) => !v)}
                      className={`w-full py-2.5 rounded-xl text-xs font-extrabold transition-colors ${
                        analyzeMode
                          ? "border border-[#484541] bg-[#1b1a17] text-[#e0deda] hover:bg-[#302e2a]"
                          : "bg-[#81b64c] hover:bg-[#72a342] text-white"
                      }`}
                    >
                      {analyzeMode ? "Hide Stockfish Analysis" : "Analyze with Stockfish"}
                    </button>
                  )}

                  <div className="pt-3 border-t border-[#363430] flex items-center justify-between text-xs text-[#9e9b94]">
                    <span>Puzzle #{puzzle.id}</span>
                    <a
                      href={puzzle.trainingUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[#a5ce76] hover:underline font-semibold"
                    >
                      Powered by Lichess ↗
                    </a>
                  </div>
                </div>

                {analyzeMode && (
                  <AnalysisLines
                    fen={fen}
                    lines={liveLines}
                    depth={liveDepth}
                    multipv={3}
                    enabled={analyzeMode}
                    waiting={false}
                  />
                )}
                {completed && <MoveTree nodes={reviewNodes} activeId={activeReviewId} onSelect={selectReviewNode} />}
              </div>
            }
          />
        )}
      </div>
    </NavigationShell>
  );
}
