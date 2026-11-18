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
import { SquareBadge } from "./chessboard/SquareBadge";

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
          customSquareStyles={customSquareStyles}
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

        <SquareBadge
          square={targetBadgeSquare}
          classification={classification}
          boardOrientation={boardOrientation}
          boardWidth={boardWidth}
          position={position}
        />
      </div>
    </div>
  );
}
