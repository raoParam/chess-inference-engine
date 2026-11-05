"use client";

import React from "react";
import { MoveAnalysis } from "../lib/api";
import { getBadgeColor } from "./MoveList";
import { formatPawns } from "@/lib/engine/format";

interface ExplanationPanelProps {
  analysis: MoveAnalysis | null;
  onExplain?: () => void;
  explainState?: "loading" | "done" | "failed";
  aiWaiting?: boolean;
  emptyText?: string;
  fen?: string;
  gameResult?: string;
  liveMate?: number | null;
}

const TITLE: Record<string, string> = {
  BRILLIANT: "is brilliant",
  GREAT: "is a great move",
  BEST: "is the best move",
  EXCELLENT: "is excellent",
  GOOD: "is a good move",
  BOOK: "is a book move",
  INACCURACY: "is an inaccuracy",
  MISS: "is a miss",
  MISTAKE: "is a mistake",
  BLUNDER: "is a blunder",
};

const TITLE_COLOR: Record<string, string> = {
  BRILLIANT: "text-[#26c2a3]",
  GREAT: "text-[#5c8bb0]",
  BEST: "text-[#81b64c]",
  EXCELLENT: "text-[#81b64c]",
  GOOD: "text-[#95bb4a]",
  BOOK: "text-[#c9a46c]",
  INACCURACY: "text-[#f5ba31]",
  MISS: "text-[#ff7769]",
  MISTAKE: "text-[#e6912c]",
  BLUNDER: "text-[#fa412d]",
};

export default function ExplanationPanel({
  analysis,
  onExplain,
  explainState,
  aiWaiting = false,
  emptyText = "Select a move",
  fen,
  gameResult,
  liveMate,
}: ExplanationPanelProps): React.JSX.Element {
  if (!analysis) {
    return (
      <div className="h-full w-full flex items-center gap-2.5">
        <div className="flex-1 min-w-0 h-full bg-[#262522] border border-[#363430] rounded-xl p-2.5 flex items-center justify-center text-center text-[#a8a6a2] text-xs">
          {emptyText}
        </div>
        <div className="shrink-0 w-[clamp(76px,21vw,96px)] flex flex-col items-center justify-center opacity-60">
          <img
            src="/coach.webp"
            alt="Coach"
            className="w-full aspect-square object-cover rounded-2xl"
          />
        </div>
      </div>
    );
  }

  const badge = getBadgeColor(analysis.classification);
  const cls = analysis.classification.toUpperCase();
  const isLlm = analysis.explanation_source === "llm";
  const isFailed = explainState === "failed";
  const hasExplanation = isLlm || isFailed;
  const isLoading = aiWaiting || explainState === "loading";

  return (
    <div className="h-full w-full flex items-center gap-2.5">
      {/* Explanation Box (Card) */}
      <div className="flex-1 min-w-0 h-full bg-[#262522] border border-[#363430] rounded-xl p-2.5 flex flex-col overflow-hidden text-[#e0deda]">
        {hasExplanation ? (
          // After explanation comes: Move header at top, explanation scrollable below
          <div className="flex flex-col h-full animate-in fade-in duration-200">
            <div className="flex items-center justify-between gap-1.5 shrink-0 pb-1 border-b border-[#363430]/40">
              <div className="flex items-center gap-1.5 min-w-0">
                <span className={`shrink-0 text-[10px] font-extrabold px-1.5 py-0.5 rounded ${badge.bg}`}>
                  {badge.label}
                </span>
                <span className={`text-[length:clamp(12px,1.7dvh,14px)] font-bold truncate ${TITLE_COLOR[cls] ?? "text-white"}`}>
                  {analysis.move_san} {TITLE[cls] ?? ""}
                </span>
              </div>
              <span className="font-mono text-[11px] bg-[#1b1a17] border border-[#363430] rounded px-1.5 py-0.5 text-white shrink-0">
                {formatPawns(analysis.eval_after, fen, gameResult, liveMate, analysis.continuation)}
              </span>
            </div>

            <div className="flex-1 min-h-0 overflow-y-auto text-[length:clamp(12px,1.6dvh,14px)] leading-snug text-[#f1f1f1] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden pt-1 pr-0.5">
              <p>{analysis.explanation}</p>
            </div>
          </div>
        ) : isLoading ? (
          // While analyzing: Rolling spinner in explanation box
          <div className="h-full flex items-center justify-center">
            <span className="h-7 w-7 rounded-full border-[2.5px] border-[#81b64c] border-t-transparent animate-spin shrink-0" />
          </div>
        ) : (
          // When explanation is not there: Move is best/good/bad at CENTER of the box
          <div className="h-full flex flex-col items-center justify-center text-center gap-1.5 px-2">
            <div className="flex items-center justify-center gap-1.5 flex-wrap">
              <span className={`text-[11px] font-extrabold px-1.5 py-0.5 rounded ${badge.bg}`}>
                {badge.label}
              </span>
              <span className={`text-[length:clamp(14px,2dvh,16px)] font-bold ${TITLE_COLOR[cls] ?? "text-white"}`}>
                {analysis.move_san} {TITLE[cls] ?? ""}
              </span>
              <span className="font-mono text-[11px] bg-[#1b1a17] border border-[#363430] rounded px-1.5 py-0.5 text-white/90">
                {formatPawns(analysis.eval_after, fen, gameResult, liveMate, analysis.continuation)}
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Outside Explanation Box: Coach Image & Attached Explain Button */}
      <div className="shrink-0 w-[clamp(76px,21vw,96px)] flex flex-col items-center justify-center">
        <img
          src="/coach.webp"
          alt="Coach"
          className="w-full aspect-square object-cover rounded-2xl shadow-md"
        />
        {isLoading ? (
          <div className="h-5 flex items-center justify-center mt-0.5">
            <span className="h-3.5 w-3.5 rounded-full border-2 border-[#81b64c] border-t-transparent animate-spin" />
          </div>
        ) : !hasExplanation && onExplain ? (
          <button
            onClick={onExplain}
            className="text-[#81b64c] hover:text-[#9fe258] text-[12px] font-black tracking-wide py-0.5 transition active:scale-95 leading-none"
          >
            Explain
          </button>
        ) : null}
      </div>
    </div>
  );
}
