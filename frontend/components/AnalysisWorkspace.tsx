"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { SVG_PIECES } from "@/lib/pieces/ChessPieceSvg";
import { useAnalysisFocus } from "@/components/NavigationShell";

export interface AnalysisPlayer {
  name: string;
  rating?: string | number | null;
  clock?: string;
}

export function AnalysisHeader({ onSettings }: { onSettings: () => void }) {
  const controlClass = "size-11 grid place-items-center rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors";
  return (
    <header className="analysis-header">
      <Link href="/" aria-label="Back to home" title="Back to home" className={controlClass}>
        <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
        </svg>
      </Link>
      <h1 className="text-center text-base sm:text-lg font-bold text-white">Analysis</h1>
      <button type="button" onClick={onSettings} title="Analysis settings" aria-label="Analysis settings" className={controlClass}>
        <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
        </svg>
      </button>
    </header>
  );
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

export function AnalysisWorkspace({ board, tools, opening }: {
  board: ReactNode;
  tools: ReactNode;
  opening?: { name?: string; eco?: string };
}) {
  const { focused, toggleFocus } = useAnalysisFocus();
  return (
    <div className="analysis-workspace">
      {focused && (
        <button type="button" onClick={toggleFocus} aria-label="Exit full screen" title="Exit full screen"
          className="analysis-focus-close size-11 grid place-items-center rounded-xl border border-[#393939] bg-[#1d1d1d] text-[#ddd] hover:text-white hover:bg-[#303030] shadow-lg">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path strokeLinecap="round" d="m6 6 12 12M18 6 6 18" />
            </svg>
        </button>
      )}
      <section className="analysis-board-column">
        {opening?.name && (
          <div className="w-full max-w-[540px] flex items-baseline gap-2 rounded-lg border border-[#363430] bg-[#262522] px-3 py-2 text-sm">
            {opening.eco && <span className="shrink-0 font-mono text-xs font-bold text-[#a5ce76]">{opening.eco}</span>}
            <span className="min-w-0 font-medium text-[#e0deda]">{opening.name}</span>
          </div>
        )}
        {board}
      </section>
      <section className="analysis-tools-column">{tools}</section>
    </div>
  );
}
