"use client";

import React, { useMemo } from "react";
import { Chess } from "chess.js";
import { SVG_PIECES, type PieceCode } from "@/lib/pieces/ChessPieceSvg";

export const MiniBoard = React.memo(function MiniBoard({
  fen,
  pgn,
  flipped = false,
}: {
  fen?: string | null;
  pgn?: string | null;
  flipped?: boolean;
}) {
  const board = useMemo(() => {
    try {
      const chess = new Chess(fen || undefined);
      if (!fen) {
        if (!pgn) return null;
        chess.loadPgn(pgn);
      }
      const squares = chess.board().flat();
      return flipped ? squares.reverse() : squares;
    } catch {
      return null;
    }
  }, [fen, pgn, flipped]);

  if (!board) {
    return (
      <div className="library-board grid place-items-center text-xs text-[#b3b5a9]">
        Preview unavailable
      </div>
    );
  }

  return (
    <div
      className="library-board"
      role="img"
      aria-label={`Board position, ${flipped ? "black" : "white"} at bottom`}
    >
      {board.map((piece, index) => {
        const light = (Math.floor(index / 8) + (index % 8)) % 2 === 0;
        const Piece = piece ? SVG_PIECES[`${piece.color}${piece.type}` as PieceCode] : null;
        return (
          <div key={index} className={`library-square ${light ? "light" : "dark"}`}>
            {Piece && <Piece className="block w-full h-full object-contain" />}
          </div>
        );
      })}
    </div>
  );
});
