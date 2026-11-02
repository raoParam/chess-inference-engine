"use client";

import React, { useEffect, useRef } from "react";
import { MoveAnalysis } from "../lib/api";

interface MoveListProps {
  moves: MoveAnalysis[];
  selectedMoveIndex: number;
  onSelectMove: (index: number) => void;
}

export const getBadgeColor = (classification?: string): { bg: string; text: string; label: string } => {
  switch (classification?.toUpperCase()) {
    case "BRILLIANT":
      return { bg: "bg-[#1baca6] text-white", text: "text-[#1baca6]", label: "!!" };
    case "GREAT":
      return { bg: "bg-[#5c8bb0] text-white", text: "text-[#5c8bb0]", label: "!" };
    case "BEST":
      return { bg: "bg-[#81b64c] text-white", text: "text-[#81b64c]", label: "★" };
    case "GOOD":
      return { bg: "bg-[#81b64c]/70 text-white font-medium", text: "text-[#81b64c]", label: "✓" };
    case "INACCURACY":
      return { bg: "bg-[#f5ba31] text-[#161512] font-bold", text: "text-[#f5ba31]", label: "?!" };
    case "MISTAKE":
      return { bg: "bg-[#e6912c] text-white", text: "text-[#e6912c]", label: "?" };
    case "BLUNDER":
      return { bg: "bg-[#fa412d] text-white", text: "text-[#fa412d]", label: "??" };
    case "BOOK":
      return { bg: "bg-[#a88b58] text-white font-bold", text: "text-[#a88b58]", label: "📖" };
    case "EXCELLENT":
      return { bg: "bg-[#81b64c]/85 text-white", text: "text-[#81b64c]", label: "👍" };
    case "MISS":
      return { bg: "bg-[#ff7769] text-white", text: "text-[#ff7769]", label: "✕" };
    default:
      return { bg: "bg-[#363430] text-[#a8a6a2]", text: "text-[#797774]", label: "-" };
  }
};

export default function MoveList({
  moves = [],
  selectedMoveIndex,
  onSelectMove,
}: MoveListProps): React.JSX.Element {
  const activeMoveRef = useRef<HTMLButtonElement | null>(null);

  // Auto-scroll active move into view
  useEffect(() => {
    if (activeMoveRef.current) {
      activeMoveRef.current.scrollIntoView({
        behavior: "smooth",
        block: "nearest",
      });
    }
  }, [selectedMoveIndex]);

  // Group moves into pairs (White, Black)
  const rows: Array<{
    moveNumber: number;
    whiteIndex?: number;
    whiteMove?: MoveAnalysis;
    blackIndex?: number;
    blackMove?: MoveAnalysis;
  }> = [];

  for (let i = 0; i < moves.length; i += 2) {
    const moveNum = Math.floor(i / 2) + 1;
    rows.push({
      moveNumber: moveNum,
      whiteIndex: i,
      whiteMove: moves[i],
      blackIndex: i + 1 < moves.length ? i + 1 : undefined,
      blackMove: i + 1 < moves.length ? moves[i + 1] : undefined,
    });
  }

  return (
    <div className="w-full bg-[#262522] border border-[#363430] rounded-xl p-3 flex-1 flex flex-col min-h-[220px] max-h-[300px] shadow-md">
      <div className="flex items-center justify-between pb-2 mb-1.5 border-b border-[#363430] px-1">
        <h3 className="text-xs font-bold text-[#a8a6a2] uppercase tracking-wider">
          Moves &amp; Quality
        </h3>
        <span className="text-[11px] text-[#797774] font-mono font-semibold">
          {moves.length} {moves.length === 1 ? "half-move" : "half-moves"}
        </span>
      </div>

      <div className="flex-1 overflow-y-auto space-y-0.5 pr-1 font-mono text-xs">
        {rows.length === 0 ? (
          <div className="text-[#797774] text-center py-8 text-xs italic">
            No moves loaded.
          </div>
        ) : (
          rows.map((row) => {
            const isWhiteSelected = row.whiteIndex === selectedMoveIndex;
            const isBlackSelected = row.blackIndex === selectedMoveIndex;

            const whiteBadge = row.whiteMove ? getBadgeColor(row.whiteMove.classification) : null;
            const blackBadge = row.blackMove ? getBadgeColor(row.blackMove.classification) : null;

            return (
              <div
                key={row.moveNumber}
                className="grid grid-cols-12 items-center px-1 py-0.5 rounded hover:bg-[#1b1a17]/40 transition text-[#e0deda]"
              >
                {/* Move Number */}
                <span className="col-span-2 text-[#797774] font-bold text-[11px] pl-1">
                  {row.moveNumber}.
                </span>

                {/* White Move */}
                <div className="col-span-5 pr-1">
                  {row.whiteMove && row.whiteIndex !== undefined && (
                    <button
                      ref={isWhiteSelected ? activeMoveRef : null}
                      onClick={() => onSelectMove(row.whiteIndex!)}
                      className={`w-full flex items-center justify-between px-2 py-1 rounded text-left transition ${
                        isWhiteSelected
                          ? "bg-[#3b3834] text-white font-bold border-l-2 border-[#81b64c] shadow-sm"
                          : "hover:bg-[#312f2b] text-[#c3c1be] hover:text-white"
                      }`}
                    >
                      <span className="font-semibold">{row.whiteMove.move_san}</span>
                      {whiteBadge && (
                        <span
                          className={`text-[9px] px-1 py-0.2 rounded font-bold tracking-tight ${whiteBadge.bg}`}
                          title={row.whiteMove.classification}
                        >
                          {whiteBadge.label}
                        </span>
                      )}
                    </button>
                  )}
                </div>

                {/* Black Move */}
                <div className="col-span-5 pl-1">
                  {row.blackMove && row.blackIndex !== undefined && (
                    <button
                      ref={isBlackSelected ? activeMoveRef : null}
                      onClick={() => onSelectMove(row.blackIndex!)}
                      className={`w-full flex items-center justify-between px-2 py-1 rounded text-left transition ${
                        isBlackSelected
                          ? "bg-[#3b3834] text-white font-bold border-l-2 border-[#81b64c] shadow-sm"
                          : "hover:bg-[#312f2b] text-[#c3c1be] hover:text-white"
                      }`}
                    >
                      <span className="font-semibold">{row.blackMove.move_san}</span>
                      {blackBadge && (
                        <span
                          className={`text-[9px] px-1 py-0.2 rounded font-bold tracking-tight ${blackBadge.bg}`}
                          title={row.blackMove.classification}
                        >
                          {blackBadge.label}
                        </span>
                      )}
                    </button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
