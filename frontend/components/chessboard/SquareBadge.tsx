"use client";

import React, { useMemo } from "react";
import { CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";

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

interface SquareBadgeProps {
  square?: string;
  classification?: string;
  boardOrientation: "white" | "black";
  boardWidth: number;
  position?: string;
}

export function SquareBadge({
  square,
  classification,
  boardOrientation,
  boardWidth,
  position = "start",
}: SquareBadgeProps): React.JSX.Element | null {
  const normalizedClass = classification ? classification.toUpperCase() : null;
  const badgeConfig = normalizedClass ? CLASSIFICATION_CONFIG[normalizedClass] : null;

  const badgePosition = useMemo(() => {
    if (!badgeConfig || !square || boardWidth <= 0) return null;
    return getSquarePixelOffsets(square, boardOrientation, boardWidth);
  }, [badgeConfig, square, boardOrientation, boardWidth]);

  if (!badgePosition || !badgeConfig) return null;

  const badgeSize = Math.max(18, Math.min(28, Math.round(badgePosition.size * 0.36)));

  return (
    <div
      key={`${square}-${normalizedClass}-${position}`}
      className="absolute pointer-events-none z-30 animate-badge-pop drop-shadow-md"
      style={{
        left: `${badgePosition.left + badgePosition.size - badgeSize - 2}px`,
        top: `${badgePosition.top + 2}px`,
      }}
      title={badgeConfig.text}
    >
      <div
        className={`rounded-full flex items-center justify-center shadow-lg border-2 border-[#161512] ${badgeConfig.bg} ${badgeConfig.border} ring-1 ring-white/40`}
        style={{
          width: `${badgeSize}px`,
          height: `${badgeSize}px`,
        }}
      >
        {badgeConfig.icon}
      </div>
    </div>
  );
}
