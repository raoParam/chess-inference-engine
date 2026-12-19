"use client";

import React from "react";
import { PIECE_THEMES, useChessTheme, type PieceTheme } from "@/lib/ChessThemeContext";

export type PieceColor = "w" | "b";
export type PieceType = "p" | "n" | "b" | "r" | "q" | "k";
export type PieceCode = `${PieceColor}${PieceType}`;

export interface SvgPieceProps {
  size?: number;
  className?: string;
  style?: React.CSSProperties;
}

export function pieceAsset(code: PieceCode, theme: PieceTheme) {
  const directory = PIECE_THEMES[theme].directory;
  return `/pieces/${directory ? directory + "/" : ""}${code}.svg`;
}

function createPiece(code: PieceCode) {
  return React.memo(function ChessPiece({ size = 48, className, style }: SvgPieceProps) {
    const { pieceTheme } = useChessTheme();
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img src={pieceAsset(code, pieceTheme)} alt="" width={size} height={size}
        className={className} style={{ padding: "3.5%", boxSizing: "border-box", objectFit: "contain", ...style }} draggable={false} />
    );
  });
}

export const WP = createPiece("wp");
export const WN = createPiece("wn");
export const WB = createPiece("wb");
export const WR = createPiece("wr");
export const WQ = createPiece("wq");
export const WK = createPiece("wk");
export const BP = createPiece("bp");
export const BN = createPiece("bn");
export const BB = createPiece("bb");
export const BR = createPiece("br");
export const BQ = createPiece("bq");
export const BK = createPiece("bk");

export const SVG_PIECES: Record<PieceCode, React.FC<SvgPieceProps>> = {
  wp: WP, wn: WN, wb: WB, wr: WR, wq: WQ, wk: WK,
  bp: BP, bn: BN, bb: BB, br: BR, bq: BQ, bk: BK,
};

export const BOARD_PIECES = Object.fromEntries(
  Object.entries(SVG_PIECES).map(([code, Piece]) => [
    code[0] + code[1].toUpperCase(),
    ({ squareWidth }: { squareWidth: number }) => <Piece size={squareWidth} />,
  ])
);
