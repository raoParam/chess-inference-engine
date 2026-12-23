"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Chess } from "chess.js";
import NavigationShell from "@/components/NavigationShell";
import ChessBoard from "@/components/ChessBoard";
import { AnalysisHeader, AnalysisWorkspace, MoveNavigation } from "@/components/AnalysisWorkspace";
import MoveTree, { type MoveTreeNode } from "@/components/MoveTree";
import { useChessCom } from "@/lib/ChessComContext";
import { useRouter } from "next/navigation";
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

export default function DailyPuzzlePage(): React.JSX.Element {
  const router = useRouter();
  const { username } = useChessCom();
  const [puzzle, setPuzzle] = useState<ReconstructedPuzzle | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [fen, setFen] = useState("start");
  const [lastMove, setLastMove] = useState<{ from: string; to: string } | undefined>(undefined);
  const [stepIndex, setStepIndex] = useState(0);
  const [hintLevel, setHintLevel] = useState<0 | 1 | 2>(0);
  const [feedback, setFeedback] = useState<{ kind: "info" | "error" | "success"; text: string } | null>(null);
  const [progress, setProgress] = useState<PuzzleProgress | null>(null);
  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");
  const [attempt, setAttempt] = useState(0);
  const completed = Boolean(puzzle && stepIndex >= puzzle.solution.length);
  const analysisUrl = puzzle ? `/analyse?${new URLSearchParams({
    fen: puzzle.initialFen,
    solution: puzzle.solution.join(" "),
    orientation: puzzle.playerColor,
    puzzle: puzzle.id,
  })}` : null;

  const postSolveSummary = useMemo(() => {
    if (!puzzle || !completed) return null;
    const sans: string[] = [];
    let isMate = false;
    let totalCaptures = 0;
    let hasCheck = false;
    let hasPromotion = false;
    try {
      const board = new Chess(puzzle.initialFen);
      for (const uci of puzzle.solution) {
        const mv = board.move({
          from: uci.slice(0, 2),
          to: uci.slice(2, 4),
          promotion: uci.length > 4 ? (uci[4] as "q" | "r" | "b" | "n") : undefined,
        });
        if (!mv) break;
        sans.push(mv.san);
        if (mv.captured) totalCaptures++;
        if (mv.promotion) hasPromotion = true;
        if (mv.san.includes("+")) hasCheck = true;
        if (mv.san.includes("#")) isMate = true;
      }
    } catch {}

    const themes = puzzle.themes.slice(0, 4).map(formatPuzzleTheme);
    const primaryTheme = themes[0] || "tactical motif";
    const whyParts: string[] = [];
    if (isMate) {
      whyParts.push(`The sequence forces checkmate using ${primaryTheme.toLowerCase()}.`);
    } else if (hasPromotion) {
      whyParts.push(`The forcing line clears the path to promote a pawn with decisive advantage.`);
    } else if (totalCaptures > 0 && hasCheck) {
      whyParts.push(`Checks keep the opponent on the defensive while exploiting the ${primaryTheme.toLowerCase()} to win material.`);
    } else if (totalCaptures > 0) {
      whyParts.push(`The line exploits a ${primaryTheme.toLowerCase()} to win key material safely.`);
    } else {
      whyParts.push(`Each move forces the opponent's reply, securing a decisive position via ${primaryTheme.toLowerCase()}.`);
    }

    return {
      themes,
      sans,
      explanation: whyParts.join(" "),
    };
  }, [puzzle, completed]);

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
    setAttempt((value) => value + 1);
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
    setAttempt((value) => value + 1);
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
    if (!puzzle || stepIndex >= puzzle.solution.length) return;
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
    [fen, puzzle, stepIndex, progress, updateProgress, username]
  );

  const hintArrows = useMemo<Array<[string, string, string]>>(() => {
    if (!puzzle || hintLevel < 2 || stepIndex >= puzzle.solution.length) return [];
    const uci = puzzle.solution[stepIndex];
    return [[uci.slice(0, 2), uci.slice(2, 4), "#81b64c"]];
  }, [puzzle, hintLevel, stepIndex]);

  const puzzleHistory = useMemo(() => {
    if (!puzzle) return { nodes: [] as MoveTreeNode[], fens: [] as string[], lastMoves: [] as Array<{ from: string; to: string } | undefined> };
    const nodes: MoveTreeNode[] = [];
    const fens: string[] = [puzzle.initialFen];
    const lastMoves: Array<{ from: string; to: string } | undefined> = [puzzle.initialLastMove];
    try {
      const board = new Chess(puzzle.initialFen);
      for (let i = 0; i < Math.min(stepIndex, puzzle.solution.length); i++) {
        const beforeFen = board.fen();
        const uci = puzzle.solution[i];
        const mv = board.move({
          from: uci.slice(0, 2),
          to: uci.slice(2, 4),
          promotion: uci.length > 4 ? (uci[4] as "q" | "r" | "b" | "n") : undefined,
        });
        if (!mv) break;
        nodes.push({
          id: `puzzle-move-${i}`,
          parentId: i > 0 ? `puzzle-move-${i - 1}` : null,
          san: mv.san,
          beforeFen,
        });
        fens.push(board.fen());
        lastMoves.push({ from: mv.from, to: mv.to });
      }
    } catch {}
    return { nodes, fens, lastMoves };
  }, [puzzle, stepIndex]);

  return (
    <NavigationShell>
      <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 lg:px-4 lg:py-2 max-w-7xl lg:max-w-[1440px] mx-auto w-full gap-3 lg:gap-2">
        <AnalysisHeader
          title="Daily Puzzle"
          onFlipBoard={() => setBoardOrientation((o) => (o === "white" ? "black" : "white"))}
        />

        {loading ? (
          <div
            role="status"
            aria-live="polite"
            className="rounded-2xl border border-[#363430] bg-[#262522] py-5 px-4 flex items-center justify-center gap-2.5 text-sm text-[#c3c0b9]"
          >
            <span className="size-4 rounded-full border-2 border-[#81b64c]/30 border-t-[#81b64c] animate-spin shrink-0" aria-hidden="true" />
            Loading today&apos;s puzzle from Lichess…
          </div>
        ) : error || !puzzle ? (
          <div
            role="alert"
            className="rounded-2xl border border-red-500/30 bg-red-950/25 p-5 text-center flex flex-col items-center gap-3"
          >
            <p className="text-sm text-red-200">{error || "Today's puzzle is unavailable."}</p>
            <button
              type="button"
              onClick={() => void loadPuzzle(true)}
              className="min-h-[44px] rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-5 py-2 text-xs font-bold text-[#1d2817] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
            >
              Retry
            </button>
          </div>
        ) : (
          <AnalysisWorkspace
            board={<>
              <ChessBoard
                id="daily-puzzle-board"
                position={fen}
                lastMove={lastMove}
                boardOrientation={boardOrientation}
                onPieceDrop={handlePieceDrop}
                arrows={hintArrows}
                mode={completed ? "review" : "interactive"}
                premoveColor={!completed ? puzzle.playerColor : undefined}
                premoveResetKey={attempt}
              />
              <MoveNavigation
                onPrev={() => {}}
                onNext={() => {}}
                canPrev={false}
                canNext={false}
              />
            </>}
            tools={
              <div className="flex flex-col gap-3 w-full">
                <div className="rounded-2xl border border-[#363430] bg-[#262522] p-3.5 sm:p-5 flex flex-col gap-3.5 w-full">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                        <h2 className="text-base font-bold text-white">Lichess Daily Puzzle</h2>
                        <span className="rounded-md bg-[#1b1a17] border border-[#363430] px-2 py-0.5 text-xs font-mono font-bold text-[#a5ce76]">
                          {puzzle.rating}
                        </span>
                      </div>
                      <p className="text-xs text-[#a8a6a2] mt-1">
                        {completed || progress?.status === "solved" || progress?.status === "assisted"
                          ? puzzle.themes.slice(0, 4).map(formatPuzzleTheme).join(" · ") || "Tactical puzzle"
                          : `${puzzle.playerColor === "white" ? "White" : "Black"} to move`}
                      </p>
                    </div>
                    {progress && progress.status !== "unattempted" && (
                      <span
                        className={`shrink-0 text-[11px] font-bold uppercase px-2 py-0.5 rounded-md ${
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
                      aria-atomic="true"
                      className={`rounded-xl border px-3.5 py-2.5 text-xs sm:text-[13px] leading-snug font-semibold ${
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
                      disabled={completed}
                      className="min-h-[44px] px-2 py-2.5 rounded-xl border border-[#363430] bg-[#1b1a17] hover:bg-[#302e2a] disabled:opacity-45 text-xs font-bold text-[#e0deda] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                    >
                      {hintLevel === 0 ? "Hint" : "Show Move"}
                    </button>
                    <button
                      type="button"
                      onClick={handleRevealSolution}
                      disabled={completed}
                      className="min-h-[44px] px-2 py-2.5 rounded-xl border border-[#363430] bg-[#1b1a17] hover:bg-[#302e2a] disabled:opacity-45 text-xs font-bold text-[#d4b184] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                    >
                      Solution
                    </button>
                    <button
                      type="button"
                      onClick={handleRetry}
                      className="min-h-[44px] px-2 py-2.5 rounded-xl border border-[#81b64c]/40 bg-[#81b64c]/15 hover:bg-[#81b64c]/25 text-xs font-bold text-[#a5ce76] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                    >
                      Retry
                    </button>
                  </div>

                  {completed && postSolveSummary && (
                    <div className="rounded-xl border border-[#81b64c]/35 bg-[#1b1a17] p-3.5 flex flex-col gap-3">
                      {postSolveSummary.themes.length > 0 && (
                        <div>
                          <p className="text-[11px] font-bold uppercase tracking-wider text-[#a8a6a2] mb-1.5">
                            Tactical Idea
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {postSolveSummary.themes.map((theme) => (
                              <span
                                key={theme}
                                className="rounded-md bg-[#81b64c]/15 border border-[#81b64c]/30 px-2 py-0.5 text-[11px] font-bold text-[#a5ce76]"
                              >
                                {theme}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {postSolveSummary.sans.length > 0 && (
                        <div>
                          <p className="text-[11px] font-bold uppercase tracking-wider text-[#a8a6a2] mb-1">
                            Winning Move Sequence
                          </p>
                          <p className="text-xs font-mono font-bold text-white leading-relaxed">
                            {postSolveSummary.sans.map((san, idx) => (
                              <span key={`${san}-${idx}`}>
                                {idx > 0 && <span className="text-[#9e9b94] mx-1">→</span>}
                                <span className={idx % 2 === 0 ? "text-[#a5ce76]" : "text-[#e0deda]"}>
                                  {san}
                                </span>
                              </span>
                            ))}
                          </p>
                        </div>
                      )}

                      <div>
                        <p className="text-[11px] font-bold uppercase tracking-wider text-[#a8a6a2] mb-1">
                          Why It Works
                        </p>
                        <p className="text-xs text-[#d1cec7] leading-relaxed">
                          {postSolveSummary.explanation}
                        </p>
                      </div>
                    </div>
                  )}

                  {(completed || progress?.status === "solved" || progress?.revealedSolution) && analysisUrl && (
                    <button
                      type="button"
                      onClick={() => router.push(analysisUrl)}
                      className="w-full min-h-[44px] py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] text-xs font-extrabold text-[#1d2817] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
                    >
                      Analyze with Stockfish
                    </button>
                  )}

                  <div className="pt-3 border-t border-[#363430] flex flex-wrap items-center justify-between gap-2 text-xs text-[#9e9b94]">
                    <span>Puzzle #{puzzle.id}</span>
                    <a
                      href={puzzle.trainingUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label="Powered by Lichess (opens in new tab)"
                      className="py-1 text-[#a5ce76] hover:underline font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] rounded"
                    >
                      Powered by Lichess ↗
                    </a>
                  </div>
                </div>

                <MoveTree
                  nodes={puzzleHistory.nodes}
                  activeId={puzzleHistory.nodes.length > 0 ? puzzleHistory.nodes[puzzleHistory.nodes.length - 1].id : null}
                  onSelect={() => {}}
                />
              </div>
            }
          />
        )}
      </div>
    </NavigationShell>
  );
}
