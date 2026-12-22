"use client";

import { useMemo } from "react";
import { Chess, Square, Move } from "chess.js";
import { BOARD_THEME } from "@/lib/constants/chessTokens";

interface SquareHighlightsOptions {
  chess: Chess;
  position?: string;
  lastMove?: { from: string; to: string };
  lastMoveColor?: string;
  selectedSquare: Square | null;
  legalMoves: Pick<Move, "to" | "captured">[];
  queuedPremoves?: { from: Square; to: Square }[];
}

export function useSquareHighlights({
  chess,
  position,
  lastMove,
  lastMoveColor,
  selectedSquare,
  legalMoves,
  queuedPremoves,
}: SquareHighlightsOptions): Record<string, React.CSSProperties> {
  // 1. Stable Base Layer: Last Move & Checked King (recomputed only when position or lastMove changes)
  const baseStyles = useMemo<Record<string, React.CSSProperties>>(() => {
    const styles: Record<string, React.CSSProperties> = {};

    // Last Move (origin and destination)
    if (lastMove?.from && lastMove?.to) {
      styles[lastMove.from] = {
        backgroundColor: BOARD_THEME.lastMoveFrom,
      };
      styles[lastMove.to] = {
        backgroundColor: lastMoveColor || BOARD_THEME.lastMoveTo,
      };
    }

    // Checked King Layer
    try {
      if (chess.inCheck()) {
        const kingSquares = chess.findPiece({ type: "k", color: chess.turn() });
        if (kingSquares && kingSquares.length > 0) {
          const kingSquare = kingSquares[0];
          styles[kingSquare] = {
            ...styles[kingSquare],
            backgroundImage: BOARD_THEME.checkHighlight,
            backgroundColor: "rgba(239, 68, 68, 0.45)",
            boxShadow: BOARD_THEME.checkShadow,
          };
        }
      }
    } catch {}

    for (const queuedPremove of queuedPremoves ?? []) {
      for (const square of [queuedPremove.from, queuedPremove.to]) {
        styles[square] = { ...styles[square], backgroundColor: "rgba(220, 55, 55, 0.55)" };
      }
    }

    return styles;
  }, [chess, position, lastMove?.from, lastMove?.to, lastMoveColor, queuedPremoves]);

  // 2. Interactive Layer: Selected Square & Legal Moves (only applied when a square is actively clicked/selected)
  return useMemo(() => {
    // When no square is selected, return the memoized baseStyles directly.
    // Preserves referential equality to avoid unnecessary React reconciliation on squares during dragging.
    if (!selectedSquare || legalMoves.length === 0) {
      return baseStyles;
    }

    const interactiveStyles: Record<string, React.CSSProperties> = { ...baseStyles };

    // Selected Square Layer (distinct gold tint with inset border)
    const existingSelected = interactiveStyles[selectedSquare] || {};
    interactiveStyles[selectedSquare] = {
      ...existingSelected,
      backgroundColor: BOARD_THEME.selectedSquare,
      boxShadow: existingSelected.boxShadow
        ? `${existingSelected.boxShadow}, ${BOARD_THEME.selectedSquareBorder}`
        : BOARD_THEME.selectedSquareBorder,
    };

    // Legal Move Indicators Layer (preserves underlying square tints)
    for (const move of legalMoves) {
      const destSquare = move.to;
      const existing = interactiveStyles[destSquare] || {};
      const indicatorGradient = move.captured
        ? BOARD_THEME.legalCaptureRing
        : BOARD_THEME.legalMoveDot;

      interactiveStyles[destSquare] = {
        ...existing,
        backgroundImage: indicatorGradient,
        cursor: "pointer",
      };
    }

    return interactiveStyles;
  }, [baseStyles, selectedSquare, legalMoves]);
}
