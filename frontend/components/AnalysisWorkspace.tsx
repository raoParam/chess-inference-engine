"use client";

import type { ReactNode } from "react";
import { SVG_PIECES } from "@/lib/pieces/ChessPieceSvg";
import { useAnalysisFocus } from "@/components/NavigationShell";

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
  const { focused, toggleFocus } = useAnalysisFocus();
  return (
    <div className="analysis-workspace">
      <section className="analysis-board-column">
        <div className="analysis-focus-controls w-full max-w-[540px] flex justify-end">
          <button type="button" onClick={toggleFocus} aria-pressed={focused}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#393939] bg-[#1d1d1d] px-2.5 py-1.5 text-xs font-semibold text-[#ddd] hover:text-white hover:bg-[#303030]">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
              <path d={focused ? "M9 3v6H3m12-6v6h6M3 15h6v6m12-6h-6v6" : "M9 3H3v6m12-6h6v6M3 15v6h6m12-6v6h-6"} />
            </svg>
            {focused ? "Exit full screen" : "Full screen"}
          </button>
        </div>
        {board}
      </section>
      <section className="analysis-tools-column">{tools}</section>
    </div>
  );
}
