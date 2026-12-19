"use client";

import { useState, useMemo, useCallback, useEffect } from "react";
import { Chess } from "chess.js";
import { MoveAnalysis } from "../api";
import { playMoveSound } from "../audio";

export function extractPgnResult(pgn?: string): string | null {
  if (!pgn) return null;
  const headerMatch = pgn.match(/\[Result\s+["'](1-0|0-1|1\/2-1\/2|½-½|\*)["']\]/i);
  if (headerMatch && headerMatch[1] && headerMatch[1] !== "*") {
    return headerMatch[1] === "½-½" ? "1/2-1/2" : headerMatch[1];
  }
  const clean = pgn.trim();
  if (clean.endsWith("1-0")) return "1-0";
  if (clean.endsWith("0-1")) return "0-1";
  if (clean.endsWith("1/2-1/2") || clean.endsWith("½-½")) return "1/2-1/2";
  return null;
}

interface UseReviewNavigationOptions {
  moves: MoveAnalysis[];
  initialIndex?: number;
  pgn?: string;
  onBeforeNavigate?: () => void;
  onStep?: (step: -1 | 1) => boolean;
  onToggleOrientation?: () => void;
}

export function useReviewNavigation({
  moves,
  initialIndex,
  pgn,
  onBeforeNavigate,
  onStep,
  onToggleOrientation,
}: UseReviewNavigationOptions) {
  const [selectedMoveIndex, setSelectedMoveIndex] = useState<number>(() => {
    if (typeof initialIndex === "number" && initialIndex >= 0) return initialIndex;
    const firstBlunder = moves.findIndex((m) => m.classification === "BLUNDER");
    return firstBlunder >= 0 ? firstBlunder : -1;
  });

  const currentAnalysis: MoveAnalysis | null = moves[selectedMoveIndex] || null;

  const { boardPosition, lastMoveSquares, isRepetition, isDraw } = useMemo(() => {
    let chess = new Chess();
    let lastMove: { from: string; to: string } | undefined = undefined;
    let replayedFromPgn = false;

    if (pgn) {
      try {
        const parsed = new Chess();
        parsed.loadPgn(pgn);
        const headers = parsed.getHeaders();
        chess = new Chess(headers.FEN || undefined);
        const history = parsed.history({ verbose: true });
        replayedFromPgn = true;
        for (let i = 0; i <= selectedMoveIndex && i < history.length; i++) {
          const res = chess.move(history[i].san);
          if (i === selectedMoveIndex) {
            lastMove = { from: res.from, to: res.to };
          }
        }
      } catch {
        replayedFromPgn = false;
        chess = new Chess();
      }
    }

    if (!replayedFromPgn) {
      for (let i = 0; i <= selectedMoveIndex && i < moves.length; i++) {
        const m = moves[i];
        if (!m) continue;
        try {
          if (m.move_san) {
            const res = chess.move(m.move_san);
            if (i === selectedMoveIndex) {
              lastMove = { from: res.from, to: res.to };
            }
          } else if (m.move_uci && m.move_uci.length >= 4) {
            const res = chess.move({
              from: m.move_uci.slice(0, 2),
              to: m.move_uci.slice(2, 4),
              promotion: m.move_uci.length > 4 ? m.move_uci[4] : undefined,
            });
            if (i === selectedMoveIndex) {
              lastMove = { from: res.from, to: res.to };
            }
          }
        } catch {
          try {
            if (m.move_uci && m.move_uci.length >= 4) {
              const res = chess.move({
                from: m.move_uci.slice(0, 2),
                to: m.move_uci.slice(2, 4),
                promotion: m.move_uci.length > 4 ? m.move_uci[4] : undefined,
              });
              if (i === selectedMoveIndex) {
                lastMove = { from: res.from, to: res.to };
              }
            }
          } catch {
            break;
          }
        }
      }
    }

    if (!lastMove && selectedMoveIndex >= 0 && moves[selectedMoveIndex]) {
      const cur = moves[selectedMoveIndex];
      if (cur.position_delta?.from_square && cur.position_delta?.to_square) {
        lastMove = { from: cur.position_delta.from_square, to: cur.position_delta.to_square };
      } else if (cur.move_uci && cur.move_uci.length >= 4) {
        lastMove = { from: cur.move_uci.slice(0, 2), to: cur.move_uci.slice(2, 4) };
      }
    }

    const rep = chess.isThreefoldRepetition();

    return {
      boardPosition: chess.fen(),
      lastMoveSquares: lastMove,
      isRepetition: rep,
      isDraw: chess.isDraw() || rep,
    };
  }, [moves, selectedMoveIndex, pgn]);

  const pgnResult = useMemo(() => extractPgnResult(pgn), [pgn]);

  const computeGameResult = useCallback(
    (fen: string, exploreMode: boolean) => {
      try {
        const c = new Chess(fen);
        if (c.isCheckmate()) {
          return c.turn() === "w" ? "0-1" : "1-0";
        }
        if (c.isDraw() || c.isStalemate() || c.isInsufficientMaterial()) {
          return "1/2-1/2";
        }
      } catch {}

      if (!exploreMode) {
        if (isRepetition || isDraw) {
          return "1/2-1/2";
        }
        if (selectedMoveIndex >= 0 && selectedMoveIndex === moves.length - 1 && pgnResult) {
          return pgnResult;
        }
      }
      return undefined;
    },
    [isRepetition, isDraw, selectedMoveIndex, moves.length, pgnResult]
  );

  const goToPrevMove = useCallback(() => {
    if (onStep?.(-1)) return;
    onBeforeNavigate?.();
    setSelectedMoveIndex((prev) => Math.max(-1, prev - 1));
  }, [onBeforeNavigate, onStep]);

  const goToNextMove = useCallback(() => {
    if (onStep?.(1)) return;
    onBeforeNavigate?.();
    setSelectedMoveIndex((prev) => {
      const nextIdx = Math.min(moves.length - 1, prev + 1);
      if (nextIdx > prev && moves[nextIdx]) {
        const m = moves[nextIdx];
        const san = m.move_san || "";
        const uci = m.move_uci || "";
        const isCap = Boolean(m.position_delta?.captured_piece || san.includes("x"));
        const isChkMate = Boolean(san.includes("#"));
        const isChk = Boolean(m.position_delta?.is_check || san.includes("+"));
        const isCastle = Boolean(
          m.position_delta?.is_castling ||
          san.startsWith("O-O") ||
          uci === "e1g1" ||
          uci === "e1c1" ||
          uci === "e8g8" ||
          uci === "e8c8"
        );
        playMoveSound(isCap, isChk, isChkMate, isCastle);
      }
      return nextIdx;
    });
  }, [moves, onBeforeNavigate, onStep]);

  const goToFirstMove = useCallback(() => {
    onBeforeNavigate?.();
    setSelectedMoveIndex(-1);
  }, [onBeforeNavigate]);

  const goToLastMove = useCallback(() => {
    onBeforeNavigate?.();
    if (moves.length > 0) {
      setSelectedMoveIndex(moves.length - 1);
    }
  }, [moves.length, onBeforeNavigate]);

  const handleSelectMove = useCallback(
    (index: number) => {
      onBeforeNavigate?.();
      if (index !== selectedMoveIndex && moves[index]) {
        const m = moves[index];
        const san = m.move_san || "";
        const uci = m.move_uci || "";
        const isCap = Boolean(m.position_delta?.captured_piece || san.includes("x"));
        const isChkMate = Boolean(san.includes("#"));
        const isChk = Boolean(m.position_delta?.is_check || san.includes("+"));
        const isCastle = Boolean(
          m.position_delta?.is_castling ||
          san.startsWith("O-O") ||
          uci === "e1g1" ||
          uci === "e1c1" ||
          uci === "e8g8" ||
          uci === "e8c8"
        );
        playMoveSound(isCap, isChk, isChkMate, isCastle);
      }
      setSelectedMoveIndex(index);
    },
    [moves, selectedMoveIndex, onBeforeNavigate]
  );

  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLSelectElement || (e.target instanceof HTMLElement && e.target.isContentEditable)) return;
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        goToPrevMove();
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        goToNextMove();
      } else if (e.key === "Home" || e.key === "ArrowUp") {
        e.preventDefault();
        goToFirstMove();
      } else if (e.key === "End" || e.key === "ArrowDown") {
        e.preventDefault();
        goToLastMove();
      } else if (e.key === "f" || e.key === "F") {
        onToggleOrientation?.();
      }
    },
    [goToPrevMove, goToNextMove, goToFirstMove, goToLastMove, onToggleOrientation]
  );

  useEffect(() => {
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [handleKeyDown]);

  return {
    selectedMoveIndex,
    setSelectedMoveIndex,
    currentAnalysis,
    boardPosition,
    lastMoveSquares,
    isRepetition,
    isDraw,
    computeGameResult,
    goToPrevMove,
    goToNextMove,
    goToFirstMove,
    goToLastMove,
    handleSelectMove,
  };
}
