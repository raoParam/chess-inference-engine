"use client";

import React, { useEffect, useRef } from "react";
import { MoveAnalysis } from "../lib/api";
import { CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";

export { getBadgeColor } from "@/lib/constants/chessTokens";

interface MoveListProps {
  moves: MoveAnalysis[];
  selectedMoveIndex: number;
  onSelectMove: (index: number) => void;
}

export default function MoveList({
  moves = [],
  selectedMoveIndex,
  onSelectMove,
}: MoveListProps): React.JSX.Element {
  const activeMoveRef = useRef<HTMLButtonElement | null>(null);

  // Auto-scroll active move into view smoothly
  useEffect(() => {
    if (activeMoveRef.current) {
      const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      activeMoveRef.current.scrollIntoView({
        behavior: reduced ? "auto" : "smooth",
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
    <div className="w-full bg-[#262522] border border-[#363430] rounded-xl p-3 flex-1 flex flex-col min-h-[220px] max-h-[300px] shadow-md select-none">
      <div className="flex items-center justify-between pb-2 mb-1.5 border-b border-[#363430] px-1">
        <div className="flex items-center gap-3">
          <h3 className="text-xs font-bold text-[#a8a6a2] uppercase tracking-wider">
            Moves &amp; Quality
          </h3>
        </div>
        <span className="text-[11px] text-[#a8a6a2] font-mono font-semibold tabular-nums">
          {moves.length} {moves.length === 1 ? "half-move" : "half-moves"}
        </span>
      </div>

      <div className="flex-1 overflow-y-auto space-y-0.5 pr-1 font-mono text-xs [scrollbar-width:thin] scrollbar-thumb-[#363430]">
        {rows.length === 0 ? (
          <div className="text-[#a8a6a2] text-center py-8 text-xs italic">
            No moves loaded.
          </div>
        ) : (
          rows.map((row) => {
            const isWhiteSelected = row.whiteIndex === selectedMoveIndex;
            const isBlackSelected = row.blackIndex === selectedMoveIndex;

            const whiteBadge =
              row.whiteMove &&
              row.whiteMove.classificationStatus !== "analyzing" &&
              row.whiteMove.classificationStatus !== "pending" &&
              row.whiteMove.classificationStatus !== "error" &&
              row.whiteMove.classificationStatus !== "failed"
                ? CLASSIFICATION_CONFIG[row.whiteMove.classification?.toUpperCase()]
                : null;
            const blackBadge =
              row.blackMove &&
              row.blackMove.classificationStatus !== "analyzing" &&
              row.blackMove.classificationStatus !== "pending" &&
              row.blackMove.classificationStatus !== "error" &&
              row.blackMove.classificationStatus !== "failed"
                ? CLASSIFICATION_CONFIG[row.blackMove.classification?.toUpperCase()]
                : null;

            return (
              <div
                key={row.moveNumber}
                className="grid grid-cols-12 items-center px-1 py-0.5 rounded hover:bg-[#1b1a17]/40 transition text-[#e0deda]"
              >
                {/* Move Number */}
                <span className="col-span-2 text-[#a8a6a2] font-bold text-[11px] pl-1 tabular-nums">
                  {row.moveNumber}.
                </span>

                {/* White Move */}
                <div className="col-span-5 pr-1 min-w-0">
                  {row.whiteMove && row.whiteIndex !== undefined && (
                    <button
                      type="button"
                      ref={isWhiteSelected ? activeMoveRef : null}
                      onClick={() => onSelectMove(row.whiteIndex!)}
                      aria-current={isWhiteSelected ? "step" : undefined}
                      className={`w-full min-h-[34px] flex items-center justify-between gap-1 px-2 py-1 rounded text-left transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                        isWhiteSelected
                          ? "bg-[#3b3834] text-white font-bold border-l-2 border-[#81b64c] shadow-sm ring-1 ring-white/10"
                          : "hover:bg-[#312f2b] text-[#c3c1be] hover:text-white"
                      }`}
                    >
                      <span className="font-semibold truncate min-w-0">{row.whiteMove.move_san || row.whiteMove.move_uci}</span>
                      {row.whiteMove?.classificationStatus === "analyzing" || row.whiteMove?.classificationStatus === "pending" ? (
                        <span role="status" className="flex items-center gap-1 shrink-0 whitespace-nowrap text-[10px] text-[#a8a6a2]">
                          <span className="h-2.5 w-2.5 shrink-0 rounded-full border border-[#81b64c] border-t-transparent animate-spin" aria-hidden="true" />
                          <span className="hidden sm:inline">Analyzing…</span>
                        </span>
                      ) : row.whiteMove?.classificationStatus === "error" || row.whiteMove?.classificationStatus === "failed" ? (
                        <span className="text-[10px] shrink-0 whitespace-nowrap text-[#fa412d]">Retry</span>
                      ) : whiteBadge ? (
                        <span
                          className={`size-5 rounded-full flex items-center justify-center text-xs leading-none shrink-0 ${whiteBadge.bg}`}
                          title={row.whiteMove.classification}
                          aria-label={row.whiteMove.classification}
                        >
                          {whiteBadge.icon}
                        </span>
                      ) : null}
                    </button>
                  )}
                </div>

                {/* Black Move */}
                <div className="col-span-5 pl-1 min-w-0">
                  {row.blackMove && row.blackIndex !== undefined && (
                    <button
                      type="button"
                      ref={isBlackSelected ? activeMoveRef : null}
                      onClick={() => onSelectMove(row.blackIndex!)}
                      aria-current={isBlackSelected ? "step" : undefined}
                      className={`w-full min-h-[34px] flex items-center justify-between gap-1 px-2 py-1 rounded text-left transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                        isBlackSelected
                          ? "bg-[#3b3834] text-white font-bold border-l-2 border-[#81b64c] shadow-sm ring-1 ring-white/10"
                          : "hover:bg-[#312f2b] text-[#c3c1be] hover:text-white"
                      }`}
                    >
                      <span className="font-semibold truncate min-w-0">{row.blackMove.move_san || row.blackMove.move_uci}</span>
                      {row.blackMove?.classificationStatus === "analyzing" || row.blackMove?.classificationStatus === "pending" ? (
                        <span role="status" className="flex items-center gap-1 shrink-0 whitespace-nowrap text-[10px] text-[#a8a6a2]">
                          <span className="h-2.5 w-2.5 shrink-0 rounded-full border border-[#81b64c] border-t-transparent animate-spin" aria-hidden="true" />
                          <span className="hidden sm:inline">Analyzing…</span>
                        </span>
                      ) : row.blackMove?.classificationStatus === "error" || row.blackMove?.classificationStatus === "failed" ? (
                        <span className="text-[10px] shrink-0 whitespace-nowrap text-[#fa412d]">Retry</span>
                      ) : blackBadge ? (
                        <span
                          className={`size-5 rounded-full flex items-center justify-center text-xs leading-none shrink-0 ${blackBadge.bg}`}
                          title={row.blackMove.classification}
                          aria-label={row.blackMove.classification}
                        >
                          {blackBadge.icon}
                        </span>
                      ) : null}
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
