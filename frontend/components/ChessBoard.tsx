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

export const CLASSIFICATION_CONFIG: Record<
  string,
  { bg: string; border: string; text: string; icon: React.ReactNode }
> = {
  BOOK: {
    bg: "bg-[#d5a47d]",
    border: "border-[#b8860b]/40",
    text: "Book Move",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round" className="w-3.5 h-3.5 text-white">
        <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z" />
        <path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z" />
      </svg>
    ),
  },
  BRILLIANT: {
    bg: "bg-[#1baca6]",
    border: "border-[#148782]/50",
    text: "Brilliant",
    icon: <span className="font-black text-white text-[11px] sm:text-xs leading-none tracking-tighter">!!</span>,
  },
  GREAT: {
    bg: "bg-[#5c8bb0]",
    border: "border-[#406a8e]/50",
    text: "Great Move",
    icon: <span className="font-black text-white text-[11px] sm:text-xs leading-none">!</span>,
  },
  BEST: {
    bg: "bg-[#81b64c]",
    border: "border-[#5e8b32]/50",
    text: "Best Move",
    icon: (
      <svg viewBox="0 0 24 24" fill="currentColor" className="w-3.5 h-3.5 text-white">
        <path d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z" />
      </svg>
    ),
  },
  EXCELLENT: {
    bg: "bg-[#96bc4b]",
    border: "border-[#729232]/50",
    text: "Excellent",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3.5} className="w-3.5 h-3.5 text-white">
        <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
      </svg>
    ),
  },
  GOOD: {
    bg: "bg-[#8b9982]",
    border: "border-[#626e5a]/50",
    text: "Good",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3.5} className="w-3.5 h-3.5 text-white">
        <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
      </svg>
    ),
  },
  INACCURACY: {
    bg: "bg-[#f7c631]",
    border: "border-[#c49b1e]/50",
    text: "Inaccuracy",
    icon: <span className="font-black text-black text-[11px] sm:text-xs leading-none">?!</span>,
  },
  MISTAKE: {
    bg: "bg-[#ffa459]",
    border: "border-[#c9742f]/50",
    text: "Mistake",
    icon: <span className="font-black text-white text-[11px] sm:text-xs leading-none">?</span>,
  },
  BLUNDER: {
    bg: "bg-[#fa412d]",
    border: "border-[#bf2a19]/50",
    text: "Blunder",
    icon: <span className="font-black text-white text-[11px] sm:text-xs leading-none tracking-tighter">??</span>,
  },
  MISS: {
    bg: "bg-[#eb6176]",
    border: "border-[#b8374a]/50",
    text: "Miss",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3.5} className="w-3.5 h-3.5 text-white">
        <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
      </svg>
    ),
  },
};

function getSquarePixelOffsets(
  square: string,
  orientation: "white" | "black",
  width: number
): { left: number; top: number; size: number } | null {
  if (!square || square.length < 2 || width <= 0) return null;
  const fileChar = square[0].toLowerCase();
  const rankNum = parseInt(square[1], 10);
  if (fileChar < "a" || fileChar > "h" || isNaN(rankNum) || rankNum < 1 || rankNum > 8) return null;

  const fileIdx = fileChar.charCodeAt(0) - 97; // 0 (a) to 7 (h)
  const rankIdx = rankNum - 1; // 0 (rank 1) to 7 (rank 8)

  const col = orientation === "white" ? fileIdx : 7 - fileIdx;
  const row = orientation === "white" ? 7 - rankIdx : rankIdx;
  const size = width / 8;

  return {
    left: col * size,
    top: row * size,
    size,
  };
}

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
  classification?: string;
  badgeSquare?: string;
  bestMoveArrow?: { from: string; to: string } | null;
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
  classification,
  badgeSquare,
  bestMoveArrow,
}: ChessBoardProps): React.JSX.Element {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [boardWidth, setBoardWidth] = useState<number>(320);
  const [reducedMotion, setReducedMotion] = useState<boolean>(false);

  useEffect(() => {
    try {
      const media = window.matchMedia("(prefers-reduced-motion: reduce)");
      setReducedMotion(media.matches);
      const listener = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
      media.addEventListener("change", listener);
      return () => media.removeEventListener("change", listener);
    } catch {}
  }, []);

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

  // Build layered highlight styles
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

  // 3. Selected Square Layer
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

  // 4. Legal Move Indicators Layer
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

      if (mode === "review") {
        return false;
      }

      if (onPieceDrop) {
        return onPieceDrop(sourceSquare, targetSquare);
      }

      return false;
    } catch {
      return false;
    }
  };

  const handleSquareClick = (square: Square): void => {
    if (selectedSquare) {
      if (selectedSquare === square) {
        setSelectedSquare(null);
        return;
      }

      const clickedPiece = chess.get(square);
      if (clickedPiece && clickedPiece.color === chess.turn()) {
        setSelectedSquare(square);
        return;
      }

      const isLegal = legalMoves.some((m) => m.to === square);
      if (isLegal) {
        if (mode === "interactive") {
          handlePieceDrop(selectedSquare, square);
        } else {
          setSelectedSquare(null);
        }
        return;
      }

      setSelectedSquare(null);
      return;
    }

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

  // Combine custom arrows: external arrows + best move arrow (green)
  const combinedArrows = useMemo(() => {
    const list: Array<[string, string, string]> = [];

    // Best move arrow (green)
    if (bestMoveArrow && bestMoveArrow.from && bestMoveArrow.to && bestMoveArrow.from !== bestMoveArrow.to) {
      list.push([bestMoveArrow.from, bestMoveArrow.to, "rgba(129, 182, 76, 0.92)"]);
    }

    // External arrows
    if (arrows && arrows.length > 0) {
      for (const a of arrows) {
        if (a && a[0] && a[1]) list.push(a);
      }
    }

    // Deduplicate custom arrows to prevent react-chessboard key collisions on `${from}-${to}`
    const seen = new Set<string>();
    const res: Array<[string, string, string]> = [];
    for (const a of list) {
      const key = `${a[0]}-${a[1]}-${a[2]}`;
      if (!seen.has(key)) {
        seen.add(key);
        res.push(a);
      }
    }
    return res;
  }, [arrows, bestMoveArrow]);

  // Compute square coordinates for the move classification badge
  const badgeTargetSquare = badgeSquare || lastMove?.to;
  const normalizedClass = classification ? classification.toUpperCase() : null;
  const badgeConfig = normalizedClass ? CLASSIFICATION_CONFIG[normalizedClass] : null;

  const badgePosition = useMemo(() => {
    if (!badgeConfig || !badgeTargetSquare || boardWidth <= 0) return null;
    return getSquarePixelOffsets(badgeTargetSquare, boardOrientation, boardWidth);
  }, [badgeConfig, badgeTargetSquare, boardOrientation, boardWidth]);

  return (
    <div
      ref={wrapRef}
      className="relative w-full min-w-0 max-w-none aspect-square rounded-xl overflow-hidden shadow-2xl border border-[#363430] bg-[#161512] flex items-center justify-center select-none"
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
        animationDuration={mode === "interactive" ? 0 : (reducedMotion ? 0 : 200)}
        customArrows={(combinedArrows as any) ?? []}
        snapToCursor={false}
        allowDragOutsideBoard={true}
        autoPromoteToQueen={true}
        customDropSquareStyle={{
          boxShadow: "inset 0 0 1px 4px rgba(255, 255, 255, 0.75)",
        }}
      />

      {/* Chess.com-style Animated Move Classification Badge on Top-Right of Landing Square */}
      {badgePosition && badgeConfig && (
        <div
          key={`${badgeTargetSquare}-${normalizedClass}-${position}`}
          className="absolute pointer-events-none z-30 animate-badge-pop drop-shadow-md"
          style={{
            left: `${badgePosition.left + badgePosition.size - Math.max(18, Math.min(28, Math.round(badgePosition.size * 0.36))) - 2}px`,
            top: `${badgePosition.top + 2}px`,
          }}
          title={badgeConfig.text}
        >
          <div
            className={`rounded-full flex items-center justify-center shadow-md border ${badgeConfig.bg} ${badgeConfig.border} ring-1 ring-white/30`}
            style={{
              width: `${Math.max(18, Math.min(28, Math.round(badgePosition.size * 0.36)))}px`,
              height: `${Math.max(18, Math.min(28, Math.round(badgePosition.size * 0.36)))}px`,
            }}
          >
            {badgeConfig.icon}
          </div>
        </div>
      )}
    </div>
  );
}
