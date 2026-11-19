"use client";

import React, { useMemo } from "react";
import { Chessboard } from "react-chessboard";
import { TouchBackend } from "react-dnd-touch-backend";
import { Chess } from "chess.js";
import { BOARD_THEME, CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";
import { useBoardDimensions } from "./chessboard/useBoardDimensions";
import { useSquareHighlights } from "./chessboard/useSquareHighlights";
import {
  useBoardInteractions,
  BoardInteractionMode,
} from "./chessboard/useBoardInteractions";
import { SquareBadge, SquareSpinner } from "./chessboard/SquareBadge";

export { BOARD_THEME, CLASSIFICATION_CONFIG };
export type { BoardInteractionMode };

const TOUCH_BACKEND_OPTIONS = {
  enableMouseEvents: true,
  enableTouchEvents: true,
  delayMouseStart: 0,
  delayTouchStart: 0,
  touchSlop: 3,
  ignoreContextMenu: true,
};

export interface ChessBoardProps {
  id?: string;
  position?: string;
  lastMove?: { from: string; to: string };
  onPieceDrop?: (sourceSquare: string, targetSquare: string, promotion?: "q" | "r" | "b" | "n") => boolean;
  boardOrientation?: "white" | "black";
  customDarkSquareColor?: string;
  customLightSquareColor?: string;
  mode?: BoardInteractionMode;
  arrows?: Array<[string, string, string]>;
  lastMoveColor?: string;
  classification?: string;
  badgeSquare?: string;
  bestMoveArrow?: { from: string; to: string } | null;
  bestMoveSan?: string;
  isAnalyzing?: boolean;
  analyzingSquare?: string;
}

export default function ChessBoard({
  id,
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
  bestMoveSan,
  isAnalyzing = false,
  analyzingSquare,
}: ChessBoardProps): React.JSX.Element {
  const { wrapRef, boardWidth, reducedMotion } = useBoardDimensions();

  // Current chess.js instance representing the current board position
  const chess = useMemo(() => {
    try {
      return new Chess(position === "start" ? undefined : position);
    } catch {
      return new Chess();
    }
  }, [position]);

  const {
    selectedSquare,
    legalMoves,
    showPromotionDialog,
    promotionToSquare,
    isDraggablePiece,
    handlePromotionCheck,
    handlePromotionPieceSelect,
    handlePieceDrop,
    handleSquareClick,
    handlePieceDragBegin,
    handlePieceDragEnd,
  } = useBoardInteractions({
    chess,
    position,
    mode,
    onPieceDrop,
  });

  const customSquareStyles = useSquareHighlights({
    chess,
    position,
    lastMove,
    lastMoveColor,
    selectedSquare,
    legalMoves,
  });

  const bestMoveOverlay = useMemo(() => {
    if (!bestMoveArrow?.from || !bestMoveArrow?.to || boardWidth <= 0) return null;
    const squareCenter = (square: string) => {
      const file = square.charCodeAt(0) - 97;
      const rank = Number(square[1]);
      const col = boardOrientation === "white" ? file : 7 - file;
      const row = boardOrientation === "white" ? 8 - rank : rank - 1;
      const size = boardWidth / 8;
      return { x: (col + 0.5) * size, y: (row + 0.5) * size, size };
    };
    const from = squareCenter(bestMoveArrow.from);
    const to = squareCenter(bestMoveArrow.to);
    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const length = Math.sqrt(dx * dx + dy * dy);
    if (length < 1) return null;
    const ux = dx / length;
    const uy = dy / length;
    const shaftStart = { x: from.x + ux * from.size * 0.28, y: from.y + uy * from.size * 0.28 };
    const shaftEnd = { x: to.x - ux * to.size * 0.32, y: to.y - uy * to.size * 0.32 };
    const perpendicular = { x: -uy, y: ux };
    const shaftWidth = Math.max(5, Math.min(8, boardWidth * 0.012));
    const headLength = Math.max(12, Math.min(20, boardWidth * 0.028));
    const headWidth = headLength * 0.75;
    const headBase = { x: shaftEnd.x - ux * headLength, y: shaftEnd.y - uy * headLength };
    const p1 = { x: headBase.x + perpendicular.x * headWidth * 0.5, y: headBase.y + perpendicular.y * headWidth * 0.5 };
    const p2 = { x: headBase.x - perpendicular.x * headWidth * 0.5, y: headBase.y - perpendicular.y * headWidth * 0.5 };

    return (
      <svg
        className="absolute inset-0 pointer-events-none z-20"
        width={boardWidth}
        height={boardWidth}
        viewBox={`0 0 ${boardWidth} ${boardWidth}`}
        aria-hidden="true"
      >
        <defs>
          <filter id="bestMoveArrowShadow" x="-30%" y="-30%" width="160%" height="160%">
            <feDropShadow dx="0" dy="1.5" stdDeviation="1.4" floodColor="#0a1a2e" floodOpacity="0.55" />
          </filter>
        </defs>
        {/* Destination circle highlight — cyan */}
        <circle cx={to.x} cy={to.y} r={to.size * 0.43} fill="rgba(56,189,248,0.18)" stroke="rgba(56,189,248,0.75)" strokeWidth="2" />
        {/* Dark outline shaft for contrast */}
        <line
          x1={shaftStart.x}
          y1={shaftStart.y}
          x2={shaftEnd.x - ux * headLength * 0.65}
          y2={shaftEnd.y - uy * headLength * 0.65}
          stroke="rgba(10,26,46,0.7)"
          strokeWidth={shaftWidth + 3}
          strokeLinecap="round"
        />
        {/* Cyan shaft */}
        <line
          x1={shaftStart.x}
          y1={shaftStart.y}
          x2={shaftEnd.x - ux * headLength * 0.65}
          y2={shaftEnd.y - uy * headLength * 0.65}
          stroke="#38BDF8"
          strokeWidth={shaftWidth}
          strokeLinecap="round"
          filter="url(#bestMoveArrowShadow)"
        />
        {/* Arrowhead with subtle dark contrast stroke */}
        <polygon
          points={`${shaftEnd.x},${shaftEnd.y} ${p1.x},${p1.y} ${p2.x},${p2.y}`}
          fill="#38BDF8"
          stroke="rgba(10,26,46,0.7)"
          strokeWidth="1.5"
          strokeLinejoin="round"
          filter="url(#bestMoveArrowShadow)"
        />
      </svg>
    );
  }, [bestMoveArrow, boardOrientation, boardWidth]);

  // Combine custom arrows: external arrows + best move arrow (green)
  const combinedArrows = useMemo(() => {
    const list: Array<[string, string, string]> = [];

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
  }, [arrows]);

  const boardSquareStyles = useMemo(() => {
    if (!bestMoveArrow?.to) return customSquareStyles;
    return {
      ...customSquareStyles,
      [bestMoveArrow.to]: {
        ...(customSquareStyles as Record<string, React.CSSProperties>)[bestMoveArrow.to],
        backgroundImage: "radial-gradient(circle, rgba(56,189,248,0.22) 0%, rgba(56,189,248,0.10) 70%, transparent 71%)",
      },
    };
  }, [customSquareStyles, bestMoveArrow?.to]);

  const targetBadgeSquare = badgeSquare || lastMove?.to;

  return (
    <div
      ref={wrapRef}
      className="relative w-full min-w-0 max-w-none aspect-square rounded-xl overflow-hidden shadow-2xl border border-[#363430] bg-[#161512] flex items-center justify-center select-none touch-none"
    >
      <div
        className="relative"
        style={{ width: boardWidth, height: boardWidth }}
      >
        <Chessboard
          id={id}
          key={id || "chess-board"}
          position={position}
          onPieceDrop={handlePieceDrop}
          onSquareClick={handleSquareClick}
          onPieceDragBegin={handlePieceDragBegin}
          onPieceDragEnd={handlePieceDragEnd}
          isDraggablePiece={isDraggablePiece}
          boardOrientation={boardOrientation}
          boardWidth={boardWidth}
          customSquareStyles={boardSquareStyles}
          customDarkSquareStyle={{ backgroundColor: customDarkSquareColor }}
          customLightSquareStyle={{ backgroundColor: customLightSquareColor }}
          animationDuration={mode === "interactive" ? 0 : (reducedMotion ? 0 : 200)}
          customArrows={(combinedArrows as any) ?? []}
          snapToCursor={false}
          allowDragOutsideBoard={true}
          autoPromoteToQueen={false}
          showPromotionDialog={showPromotionDialog}
          promotionToSquare={promotionToSquare}
          promotionDialogVariant="vertical"
          onPromotionCheck={handlePromotionCheck as any}
          onPromotionPieceSelect={handlePromotionPieceSelect}
          customDropSquareStyle={{
            boxShadow: "inset 0 0 1px 4px rgba(255, 255, 255, 0.75)",
          }}
          customDndBackend={TouchBackend}
          customDndBackendOptions={TOUCH_BACKEND_OPTIONS}
        />

        {bestMoveOverlay}

        {isAnalyzing ? (
          <SquareSpinner
            square={analyzingSquare || lastMove?.to}
            boardOrientation={boardOrientation}
            boardWidth={boardWidth}
          />
        ) : (
          <SquareBadge
            square={targetBadgeSquare}
            classification={classification}
            boardOrientation={boardOrientation}
            boardWidth={boardWidth}
            position={position}
          />
        )}
      </div>
    </div>
  );
}
