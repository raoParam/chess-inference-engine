"use client";

import React from "react";
import { MoveAnalysis } from "../lib/api";

interface MoveListProps {
  moves: MoveAnalysis[];
  selectedMoveIndex: number;
  onSelectMove: (index: number) => void;
}

export const getBadgeColor = (classification?: string): { bg: string; text: string; label: string } => {
  switch (classification?.toUpperCase()) {
    case "BRILLIANT":
      return { bg: "bg-[#7c3aed] text-white", text: "text-[#7c3aed]", label: "!!" };
    case "GREAT":
      return { bg: "bg-[#0d9488] text-white", text: "text-[#0d9488]", label: "!" };
    case "BEST":
      return { bg: "bg-[#16a34a] text-white", text: "text-[#16a34a]", label: "★" };
    case "GOOD":
      return { bg: "bg-[#4ade80] text-slate-950 font-medium", text: "text-[#4ade80]", label: "✓" };
    case "INACCURACY":
      return { bg: "bg-[#ca8a04] text-white", text: "text-[#ca8a04]", label: "?!" };
    case "MISTAKE":
      return { bg: "bg-[#ea580c] text-white", text: "text-[#ea580c]", label: "?" };
    case "BLUNDER":
      return { bg: "bg-[#dc2626] text-white", text: "text-[#dc2626]", label: "??" };
    default:
      return { bg: "bg-slate-700 text-slate-200", text: "text-slate-400", label: "-" };
  }
};

export default function MoveList({
  moves = [],
  selectedMoveIndex,
  onSelectMove,
}: MoveListProps): React.JSX.Element {
  // Group moves into pairs (White, Black) for standard chess score sheet display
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
    <div className="w-full bg-slate-900 border border-slate-800 rounded-xl p-4 h-[520px] flex flex-col shadow-lg">
      <div className="flex items-center justify-between pb-3 mb-2 border-b border-slate-800">
        <h3 className="text-base font-semibold text-slate-200">Move List</h3>
        <span className="text-xs text-slate-400 font-mono">
          {moves.length} {moves.length === 1 ? "half-move" : "moves"}
        </span>
      </div>

      <div className="flex-1 overflow-y-auto space-y-1 pr-1 font-mono text-sm">
        {rows.length === 0 ? (
          <div className="text-slate-500 text-center py-12 text-sm italic">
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
                className="grid grid-cols-12 items-center px-2 py-1.5 rounded hover:bg-slate-800/60 transition text-slate-300"
              >
                {/* Move Number */}
                <span className="col-span-2 text-slate-500 font-semibold">
                  {row.moveNumber}.
                </span>

                {/* White Move */}
                <div className="col-span-5 pr-1">
                  {row.whiteMove && row.whiteIndex !== undefined && (
                    <button
                      onClick={() => onSelectMove(row.whiteIndex!)}
                      className={`w-full flex items-center justify-between px-2 py-1 rounded text-left transition ${
                        isWhiteSelected
                          ? "bg-indigo-600/30 text-indigo-200 border border-indigo-500/50 font-bold"
                          : "hover:bg-slate-800 text-slate-200"
                      }`}
                    >
                      <span>{row.whiteMove.move_san}</span>
                      {whiteBadge && (
                        <span
                          className={`text-[10px] px-1.5 py-0.5 rounded font-bold uppercase tracking-wider ${whiteBadge.bg}`}
                          title={row.whiteMove.classification}
                        >
                          {row.whiteMove.classification}
                        </span>
                      )}
                    </button>
                  )}
                </div>

                {/* Black Move */}
                <div className="col-span-5 pl-1">
                  {row.blackMove && row.blackIndex !== undefined && (
                    <button
                      onClick={() => onSelectMove(row.blackIndex!)}
                      className={`w-full flex items-center justify-between px-2 py-1 rounded text-left transition ${
                        isBlackSelected
                          ? "bg-indigo-600/30 text-indigo-200 border border-indigo-500/50 font-bold"
                          : "hover:bg-slate-800 text-slate-200"
                      }`}
                    >
                      <span>{row.blackMove.move_san}</span>
                      {blackBadge && (
                        <span
                          className={`text-[10px] px-1.5 py-0.5 rounded font-bold uppercase tracking-wider ${blackBadge.bg}`}
                          title={row.blackMove.classification}
                        >
                          {row.blackMove.classification}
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
