"use client";

import React, { useEffect, useMemo, useState } from "react";
import { CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";

const ANALYZING_CYCLE = [
  "BRILLIANT",
  "GOOD",
  "BEST",
  "BOOK",
  "INACCURACY",
  "MISTAKE",
  "BLUNDER",
] as const;

export function getSquarePixelOffsets(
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

  const badgeSize = Math.max(16, Math.min(36, Math.round(badgePosition.size * 0.42)));

  return (
    <div
      key={`${square}-${normalizedClass}-${position}`}
      className="absolute pointer-events-none z-30 animate-badge-pop drop-shadow-md"
      style={{
        left: `${Math.min(boardWidth - badgeSize - 2, badgePosition.left + badgePosition.size - badgeSize * 0.65)}px`,
        top: `${Math.max(2, badgePosition.top - badgeSize * 0.25)}px`,
      }}
      title={badgeConfig.text}
    >
      <div
        className={`relative rounded-full flex items-center justify-center shadow-md ${badgeConfig.bg}`}
        style={{
          width: `${badgeSize}px`,
          height: `${badgeSize}px`,
          fontSize: badgeSize * 0.62,
        }}
      >
        {badgeConfig.icon}
      </div>
    </div>
  );
}

export function SquareSpinner({
  square,
  boardOrientation,
  boardWidth,
  variant = "flipping",
}: {
  square?: string;
  boardOrientation: "white" | "black";
  boardWidth: number;
  variant?: "flipping" | "simple";
}): React.JSX.Element | null {
  const [cycleIndex, setCycleIndex] = useState(0);

  useEffect(() => {
    if (variant !== "flipping" || !square || boardWidth <= 0) return;
    const id = window.setInterval(() => {
      setCycleIndex((prev) => (prev + 1) % ANALYZING_CYCLE.length);
    }, 240);
    return () => window.clearInterval(id);
  }, [variant, square, boardWidth]);

  const badgePosition = useMemo(() => {
    if (!square || boardWidth <= 0) return null;
    return getSquarePixelOffsets(square, boardOrientation, boardWidth);
  }, [square, boardOrientation, boardWidth]);

  if (!badgePosition) return null;

  const spinnerSize = Math.max(16, Math.min(36, Math.round(badgePosition.size * 0.42)));

  if (variant === "simple") {
    return (
      <div
        className="absolute pointer-events-none z-30 flex items-center justify-center drop-shadow-md"
        style={{
          left: `${Math.min(boardWidth - spinnerSize - 2, badgePosition.left + badgePosition.size - spinnerSize * 0.65)}px`,
          top: `${Math.max(2, badgePosition.top - spinnerSize * 0.25)}px`,
          width: `${spinnerSize}px`,
          height: `${spinnerSize}px`,
        }}
        title="Analyzing move..."
      >
        <div className="w-full h-full rounded-full border-2 border-[#81b64c] border-t-transparent animate-spin bg-[#161512]/90 shadow-lg" />
      </div>
    );
  }

  const activeKey = ANALYZING_CYCLE[cycleIndex];
  const badgeConfig = CLASSIFICATION_CONFIG[activeKey];

  return (
    <div
      className="absolute pointer-events-none z-30 flex items-center justify-center drop-shadow-md"
      style={{
        left: `${Math.min(boardWidth - spinnerSize - 2, badgePosition.left + badgePosition.size - spinnerSize * 0.65)}px`,
        top: `${Math.max(2, badgePosition.top - spinnerSize * 0.25)}px`,
      }}
      title="Analyzing move..."
    >
      <div
        className={`rounded-full flex items-center justify-center shadow-md ${badgeConfig.bg} transition-colors duration-200 ease-in-out`}
        style={{
          width: `${spinnerSize}px`,
          height: `${spinnerSize}px`,
          fontSize: spinnerSize * 0.62,
        }}
      >
        <span key={activeKey} className="flex items-center justify-center w-full h-full animate-badge-swap">
          {badgeConfig.icon}
        </span>
      </div>
    </div>
  );
}
