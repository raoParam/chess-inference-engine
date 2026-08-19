"use client";

import React from "react";
import { Chessboard } from "react-chessboard";

interface ChessBoardProps {
  position?: string;
  lastMove?: { from: string; to: string };
  onPieceDrop?: (sourceSquare: string, targetSquare: string) => boolean;
  boardOrientation?: "white" | "black";
}

export default function ChessBoard({
  position = "start",
  lastMove,
  onPieceDrop,
  boardOrientation = "white",
}: ChessBoardProps): React.JSX.Element {
  // Build highlight styles for last move
  const customSquareStyles: Record<string, React.CSSProperties> = {};

  if (lastMove?.from && lastMove?.to) {
    customSquareStyles[lastMove.from] = {
      backgroundColor: "rgba(99, 102, 241, 0.45)", // Indigo accent
    };
    customSquareStyles[lastMove.to] = {
      backgroundColor: "rgba(99, 102, 241, 0.65)", // Slightly brighter destination
    };
  }

  return (
    <div className="w-full max-w-[520px] aspect-square rounded-xl overflow-hidden shadow-2xl border border-slate-800 bg-slate-950 flex items-center justify-center">
      <Chessboard
        position={position}
        onPieceDrop={onPieceDrop}
        boardOrientation={boardOrientation}
        boardWidth={520}
        customSquareStyles={customSquareStyles}
        customDarkSquareStyle={{ backgroundColor: "#475569" }} // Slate 600
        customLightSquareStyle={{ backgroundColor: "#cbd5e1" }} // Slate 300
        animationDuration={200}
      />
    </div>
  );
}
