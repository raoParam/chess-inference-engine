"use client";

import React, { useMemo, useState, useEffect, useRef } from "react";
import { Chessboard } from "react-chessboard";
import { Chess, Square } from "chess.js";

// Reusable classic chess.com-inspired visual theme palette
export const BOARD_THEME = {
  lightSquare: "#eeeed2", // Warm cream / light tan
  darkSquare: "#779952", // Natural muted olive green
  lastMoveFrom: "rgba(205, 210, 106, 0.45)", // Translucent yellow-green for move origin
  lastMoveTo: "rgba(205, 210, 106, 0.7)", // Prominent translucent yellow-green for destination
  selectedSquare: "rgba(247, 214, 76, 0.75)", // Vibrant warm gold for active selection
  selectedSquareBorder: "inset 0 0 0 3px rgba(234, 179, 8, 0.9)", // Distinct inset border for selected square
  checkHighlight: "radial-gradient(ellipse at center, rgba(239, 68, 68, 0.85) 0%, rgba(220, 38, 38, 0.45) 50%, rgba(220, 38, 38, 0) 80%)",
  checkShadow: "inset 0 0 8px 2px rgba(220, 38, 38, 0.5)", // Subtle red glow for checked king
  legalMoveDot: "radial-gradient(circle, rgba(0, 0, 0, 0.25) 22%, transparent 23%)",
  legalCaptureRing: "radial-gradient(circle, transparent 54%, rgba(0, 0, 0, 0.28) 55%, rgba(0, 0, 0, 0.28) 70%, transparent 71%)",
};

export type BoardInteractionMode = "review" | "interactive";

interface ChessBoardProps {
  position?: string;
  lastMove?: { from: string; to: string };
  onPieceDrop?: (sourceSquare: string, targetSquare: string) => boolean;
  boardOrientation?: "white" | "black";
  customDarkSquareColor?: string;
  customLightSquareColor?: string;
  mode?: BoardInteractionMode;
  arrows?: Array<[string, string, string]>;
  lastMoveColor?: string;
}

export default function ChessBoard({
  position = "start",
  lastMove,
  onPieceDrop,
  boardOrientation = "white",
  customDarkSquareColor = BOARD_THEME.darkSquare,
  customLightSquareColor = BOARD_THEME.lightSquare,
  mode = "review",
  arrows,
  lastMoveColor,
}: ChessBoardProps): React.JSX.Element {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [boardWidth, setBoardWidth] = useState<number>(320);
  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    setBoardWidth(Math.floor(el.clientWidth));
    const ro = new ResizeObserver(([entry]) => setBoardWidth(Math.floor(entry.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const [selectedSquare, setSelectedSquare] = useState<Square | null>(null);

  // Current chess.js instance representing the current board position
  const chess = useMemo(() => {
    try {
      return new Chess(position === "start" ? undefined : position);
    } catch {
      return new Chess();
    }
  }, [position]);

  // Reset selection whenever the position changes (e.g. navigating PGN moves)
  useEffect(() => {
    setSelectedSquare(null);
  }, [position]);

  // Calculate legal destination moves for the selected piece
  const legalMoves = useMemo(() => {
    if (!selectedSquare) return [];
    try {
      const piece = chess.get(selectedSquare);
      if (!piece || piece.color !== chess.turn()) return [];
      return chess.moves({ square: selectedSquare, verbose: true });
    } catch {
      return [];
    }
  }, [chess, selectedSquare]);

  // Build layered highlight styles according to state priority:
  // Check > Selected > Last Move > Legal Destinations
  const customSquareStyles: Record<string, React.CSSProperties> = {};

  // 1. Base Layer: Last Move (source and destination)
  if (lastMove?.from && lastMove?.to) {
    customSquareStyles[lastMove.from] = {
      backgroundColor: BOARD_THEME.lastMoveFrom,
    };
    customSquareStyles[lastMove.to] = {
      backgroundColor: BOARD_THEME.lastMoveTo,
    };
    if (lastMoveColor) customSquareStyles[lastMove.to] = { backgroundColor: lastMoveColor };
  }

  // 2. Checked King Layer
  if (chess.inCheck()) {
    const kingSquares = chess.findPiece({ type: "k", color: chess.turn() });
    if (kingSquares && kingSquares.length > 0) {
      const kingSquare = kingSquares[0];
      customSquareStyles[kingSquare] = {
        ...customSquareStyles[kingSquare],
        background: BOARD_THEME.checkHighlight,
        backgroundColor: "rgba(239, 68, 68, 0.55)",
        boxShadow: BOARD_THEME.checkShadow,
      };
    }
  }

  // 3. Selected Square Layer (with distinct gold fill + inset ring)
  if (selectedSquare) {
    const existing = customSquareStyles[selectedSquare] || {};
    customSquareStyles[selectedSquare] = {
      ...existing,
      backgroundColor: BOARD_THEME.selectedSquare,
      boxShadow: existing.boxShadow
        ? `${existing.boxShadow}, ${BOARD_THEME.selectedSquareBorder}`
        : BOARD_THEME.selectedSquareBorder,
    };
  }

  // 4. Legal Move Indicators Layer (preserves underlying background tint if present)
  for (const move of legalMoves) {
    const destSquare = move.to;
    const existing = customSquareStyles[destSquare] || {};
    const indicatorGradient = move.captured
      ? BOARD_THEME.legalCaptureRing
      : BOARD_THEME.legalMoveDot;

    customSquareStyles[destSquare] = {
      ...existing,
      background: indicatorGradient,
    };
  }

  // Only allow dragging pieces belonging to the side to move
  const isDraggablePiece = ({ piece }: { piece: string }): boolean => {
    const pieceColor = piece.startsWith("w") ? "w" : "b";
    return pieceColor === chess.turn();
  };

  // Validate drops according to official chess rules
  const handlePieceDrop = (
    sourceSquare: string,
    targetSquare: string
  ): boolean => {
    setSelectedSquare(null);

    try {
      const pieceOnSource = chess.get(sourceSquare as Square);
      if (!pieceOnSource || pieceOnSource.color !== chess.turn()) {
        return false;
      }

      const isPromotion =
        pieceOnSource.type === "p" &&
        ((pieceOnSource.color === "w" && targetSquare.endsWith("8")) ||
         (pieceOnSource.color === "b" && targetSquare.endsWith("1")));

      const tempGame = new Chess(chess.fen());
      const move = tempGame.move({
        from: sourceSquare,
        to: targetSquare,
        promotion: isPromotion ? "q" : undefined,
      });

      if (!move) {
        return false;
      }

      // In review mode, dragging/dropping is read-only for move inspection; moves are not committed
      if (mode === "review") {
        return false;
      }

      if (onPieceDrop) {
        return onPieceDrop(sourceSquare, targetSquare);
      }

      // Preserve existing position and snap piece back if no external drop handler
      return false;
    } catch {
      return false;
    }
  };

  const handleSquareClick = (square: Square): void => {
    // If a square is already selected
    if (selectedSquare) {
      // Clicking the same square deselects it
      if (selectedSquare === square) {
        setSelectedSquare(null);
        return;
      }

      // If clicking another piece belonging to the side to move, switch selection
      const clickedPiece = chess.get(square);
      if (clickedPiece && clickedPiece.color === chess.turn()) {
        setSelectedSquare(square);
        return;
      }

      // If clicking a legal destination square
      const isLegal = legalMoves.some((m) => m.to === square);
      if (isLegal) {
        if (mode === "interactive") {
          handlePieceDrop(selectedSquare, square);
        } else {
          // In review mode, destination clicks do not commit moves
          setSelectedSquare(null);
        }
        return;
      }

      // Otherwise deselect
      setSelectedSquare(null);
      return;
    }

    // No square currently selected: select piece if it belongs to the active side
    const piece = chess.get(square);
    if (piece && piece.color === chess.turn()) {
      setSelectedSquare(square);
    }
  };

  const handlePieceDragBegin = (_piece: string, sourceSquare: Square): void => {
    const pieceOnSource = chess.get(sourceSquare);
    if (pieceOnSource && pieceOnSource.color === chess.turn()) {
      setSelectedSquare(sourceSquare);
    } else {
      setSelectedSquare(null);
    }
  };

  const handlePieceDragEnd = (): void => {
    setSelectedSquare(null);
  };

  // Deduplicate custom arrows to prevent react-chessboard key collisions on `${from}-${to}`
  const uniqueArrows = useMemo(() => {
    if (!arrows || arrows.length === 0) return [];
    const seen = new Set<string>();
    const res: Array<[string, string, string]> = [];
    for (const a of arrows) {
      if (!a || !a[0] || !a[1] || a[0] === a[1]) continue;
      const key = `${a[0]}-${a[1]}`;
      if (!seen.has(key)) {
        seen.add(key);
        res.push(a);
      }
    }
    return res;
  }, [arrows]);

  return (
    <div
      ref={wrapRef}
      className="w-full min-w-0 max-w-[560px] aspect-square rounded-xl overflow-hidden shadow-2xl border border-[#363430] bg-[#161512] flex items-center justify-center"
    >
      <Chessboard
        position={position}
        onPieceDrop={handlePieceDrop}
        onSquareClick={handleSquareClick}
        onPieceDragBegin={handlePieceDragBegin}
        onPieceDragEnd={handlePieceDragEnd}
        isDraggablePiece={isDraggablePiece}
        boardOrientation={boardOrientation}
        boardWidth={boardWidth}
        customSquareStyles={customSquareStyles}
        customDarkSquareStyle={{ backgroundColor: customDarkSquareColor }}
        customLightSquareStyle={{ backgroundColor: customLightSquareColor }}
        animationDuration={mode === "interactive" ? 0 : 150}
        customArrows={(uniqueArrows as any) ?? []}
      />
    </div>
  );
}
