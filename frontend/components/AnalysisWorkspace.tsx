"use client";

import type { ReactNode } from "react";
import { SVG_PIECES } from "@/lib/pieces/ChessPieceSvg";

export interface AnalysisPlayer {
  name: string;
  rating?: string | number | null;
  clock?: string;
}

export function AnalysisPlayerRow({ color, player }: { color: "white" | "black"; player?: AnalysisPlayer }) {
  const King = SVG_PIECES[color === "white" ? "wk" : "bk"];
  return (
    <div className="analysis-player">
      <div className="flex items-center min-w-0 gap-2.5">
        <div className="size-9 rounded-md bg-[#343434] flex items-center justify-center shrink-0">
          <King size={32} />
        </div>
        <span className="truncate text-sm font-semibold text-[#eee]">{player?.name || (color === "white" ? "White" : "Black")}</span>
        {player?.rating && <span className="text-xs text-[#b3b3b3] tabular-nums shrink-0">{player.rating}</span>}
      </div>
      {player?.clock && <span className="analysis-clock" aria-label={`${color} clock ${player.clock}`}>{player.clock}</span>}
    </div>
  );
}

export function AnalysisWorkspace({ board, tools }: { board: ReactNode; tools: ReactNode }) {
  return (
    <div className="analysis-workspace">
      <section className="analysis-board-column">{board}</section>
      <section className="analysis-tools-column">{tools}</section>
    </div>
  );
}
