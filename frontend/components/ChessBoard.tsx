"use client";

import React, { useEffect, useMemo, useRef } from "react";
import { Chessboard } from "react-chessboard";
import { TouchBackend } from "react-dnd-touch-backend";
import { Chess } from "chess.js";
import { BOARD_PIECES } from "@/lib/pieces/ChessPieceSvg";
import { BOARD_THEMES, useChessTheme } from "@/lib/ChessThemeContext";
import { BOARD_THEME, CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";
import { useBoardDimensions } from "./chessboard/useBoardDimensions";
import { useSquareHighlights } from "./chessboard/useSquareHighlights";
import {
  useBoardInteractions,
  BoardInteractionMode,
  type PromotionPieceOption,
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
  onPieceDrop?: (sourceSquare: string, targetSquare: string, promotion?: "q" | "r" | "b" | "n", isPremove?: boolean) => boolean;
  boardOrientation?: "white" | "black";
  customDarkSquareColor?: string;
  customLightSquareColor?: string;
  mode?: BoardInteractionMode;
  premoveColor?: "white" | "black";
  premoveResetKey?: string | number;
  arrows?: Array<[string, string, string]>;
  lastMoveColor?: string;
  classification?: string;
  badgeSquare?: string;
  bestMoveArrow?: { from: string; to: string } | null;
  bestMoveSan?: string;
  isAnalyzing?: boolean;
  analyzingSquare?: string;
  loaderAnimation?: "flipping" | "simple";
  gameResult?: string;
}

export default function ChessBoard({
  id,
  position = "start",
  lastMove,
  onPieceDrop,
  boardOrientation = "white",
  customDarkSquareColor,
  customLightSquareColor,
  mode = "review",
  premoveColor,
  premoveResetKey,
  arrows,
  lastMoveColor,
  classification,
  badgeSquare,
  bestMoveArrow,
  bestMoveSan,
  isAnalyzing = false,
  analyzingSquare,
  loaderAnimation = "flipping",
  gameResult,
}: ChessBoardProps): React.JSX.Element {
  const { wrapRef, boardWidth, reducedMotion } = useBoardDimensions();
  const { boardTheme } = useChessTheme();
  const theme = BOARD_THEMES[boardTheme];
  const previousPosition = useRef(position);

  // Current chess.js instance representing the current board position
  const chess = useMemo(() => {
    try {
      return new Chess(position === "start" ? undefined : position);
    } catch {
      return new Chess();
    }
  }, [position]);
  const promotionTransition = useMemo(() => {
    if (previousPosition.current === position || !lastMove) return false;
    try {
      const before = new Chess(previousPosition.current === "start" ? undefined : previousPosition.current);
      const from = lastMove.from as import("chess.js").Square;
      const to = lastMove.to as import("chess.js").Square;
      return before.get(from)?.type === "p" && Boolean(chess.get(to) && chess.get(to)?.type !== "p");
    } catch { return false; }
  }, [position, lastMove, chess]);
  useEffect(() => { previousPosition.current = position; }, [position]);

  const {
    selectedSquare,
    queuedPremoves,
    wasPremoveExecuted,
    displayPosition,
    cancelPremove,
    legalMoves,
    showPromotionDialog,
    promotionFromSquare,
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
    premoveColor,
    premoveResetKey,
    onPieceDrop,
  });

  const customSquareStyles = useSquareHighlights({
    chess,
    position,
    lastMove,
    lastMoveColor,
    selectedSquare,
    legalMoves,
    queuedPremoves,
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
    const shaftWidth = from.size * 0.22;
    const headLength = from.size * 0.34;
    const headWidth = from.size * 0.52;
    const tip = { x: to.x, y: to.y };
    const base = { x: tip.x - ux * headLength, y: tip.y - uy * headLength };
    const start = { x: from.x + ux * from.size * 0.12, y: from.y + uy * from.size * 0.12 };
    const offset = (point: { x: number; y: number }, width: number) =>
      `${point.x - uy * width},${point.y + ux * width}`;
    const points = [
      offset(start, shaftWidth / 2),
      offset(base, shaftWidth / 2),
      offset(base, headWidth / 2),
      `${tip.x},${tip.y}`,
      offset(base, -headWidth / 2),
      offset(base, -shaftWidth / 2),
      offset(start, -shaftWidth / 2),
    ].join(" ");

    return (
      <svg className="absolute inset-0 pointer-events-none z-20" width={boardWidth} height={boardWidth}
        viewBox={`0 0 ${boardWidth} ${boardWidth}`} aria-hidden="true">
        <polygon points={points} fill="#a6c650" opacity={0.66} strokeLinejoin="round" />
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
      const key = `${a[0]}-${a[1]}`;
      if (!seen.has(key)) {
        seen.add(key);
        res.push(a);
      }
    }
    return res;
  }, [arrows]);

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
          position={displayPosition as React.ComponentProps<typeof Chessboard>["position"]}
          customPieces={BOARD_PIECES}
          onPieceDrop={handlePieceDrop}
          onSquareClick={handleSquareClick}
          onSquareRightClick={queuedPremoves.length ? cancelPremove : undefined}
          onPieceDragBegin={handlePieceDragBegin}
          onPieceDragEnd={handlePieceDragEnd}
          isDraggablePiece={isDraggablePiece}
          boardOrientation={boardOrientation}
          boardWidth={boardWidth}
          customSquareStyles={customSquareStyles}
          customDarkSquareStyle={{ backgroundColor: customDarkSquareColor ?? theme.dark }}
          customLightSquareStyle={{ backgroundColor: customLightSquareColor ?? theme.light }}
          animationDuration={reducedMotion || promotionTransition || queuedPremoves.length || wasPremoveExecuted ? 0 : 180}
          customArrows={(combinedArrows as any) ?? []}
          snapToCursor={false}
          allowDragOutsideBoard={true}
          autoPromoteToQueen={false}
          showPromotionDialog={false}
          promotionToSquare={null}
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

        {showPromotionDialog && promotionToSquare && boardWidth > 0 && (() => {
          const squareSize = boardWidth / 8;
          const fileIdx = promotionToSquare.charCodeAt(0) - 97;
          const rankNum = Number(promotionToSquare[1]);
          const col = boardOrientation === "white" ? fileIdx : 7 - fileIdx;
          const isTopEdge = boardOrientation === "white" ? rankNum === 8 : rankNum === 1;
          const color = rankNum === 1 ? "b" : "w";
          const options: Array<"Q" | "R" | "N" | "B"> = isTopEdge
            ? ["Q", "R", "N", "B"]
            : ["B", "N", "R", "Q"];
          const left = col * squareSize;
          const top = isTopEdge ? 0 : boardWidth - squareSize * options.length;

          return (
            <>
              <div
                aria-label="Cancel promotion"
                onClick={() => handlePromotionPieceSelect(undefined)}
                onContextMenu={(e) => {
                  e.preventDefault();
                  handlePromotionPieceSelect(undefined);
                }}
                className="absolute inset-0 z-40 bg-black/20"
              />
              <div
                role="dialog"
                aria-label="Choose promotion piece"
                className="absolute z-50 flex flex-col rounded-md overflow-hidden shadow-2xl bg-[#f4f2ee] ring-1 ring-black/20"
                style={{
                  left: `${left}px`,
                  top: `${top}px`,
                  width: `${squareSize}px`,
                  height: `${squareSize * options.length}px`,
                }}
              >
                {options.map((piece) => {
                  const key = `${color}${piece}` as PromotionPieceOption;
                  const renderPiece = BOARD_PIECES[key];
                  return (
                    <button
                      key={key}
                      type="button"
                      data-piece={key}
                      aria-label={`Promote to ${piece === "Q" ? "Queen" : piece === "R" ? "Rook" : piece === "N" ? "Knight" : "Bishop"}`}
                      onClick={() =>
                        handlePromotionPieceSelect(
                          key,
                          promotionFromSquare ?? undefined,
                          promotionToSquare
                        )
                      }
                      className="flex items-center justify-center shrink-0 hover:bg-[#dfe8d2] active:scale-95 transition-colors cursor-pointer"
                      style={{ width: `${squareSize}px`, height: `${squareSize}px` }}
                    >
                      {renderPiece({ squareWidth: squareSize * 0.9 })}
                    </button>
                  );
                })}
              </div>
            </>
          );
        })()}

        {isAnalyzing ? (
          <SquareSpinner
            square={analyzingSquare || lastMove?.to}
            boardOrientation={boardOrientation}
            boardWidth={boardWidth}
            variant={loaderAnimation}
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
        {gameResult && (
          <div key={`${position}:${gameResult}`} role="status" className="board-result absolute inset-0 z-30 grid place-items-center">
            <span className="rounded-2xl bg-[#161512]/90 px-6 py-3 text-3xl sm:text-5xl font-black text-white shadow-xl tabular-nums">
              {gameResult}
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
