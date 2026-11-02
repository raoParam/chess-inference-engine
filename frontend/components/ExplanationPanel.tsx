"use client";

import React from "react";
import { MoveAnalysis } from "../lib/api";
import { getBadgeColor } from "./MoveList";

interface ExplanationPanelProps {
  analysis: MoveAnalysis | null;
  onExplain?: () => void;
  explainState?: "loading" | "done" | "failed";
  aiWaiting?: boolean;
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
}: ExplanationPanelProps): React.JSX.Element {
  if (!analysis) {
    return (
      <div className="w-full bg-[#262522] border border-[#363430] rounded-xl p-6 flex flex-col items-center justify-center text-center text-[#a8a6a2] min-h-[140px]">
        <span className="text-2xl mb-2">♟️</span>
        <p className="text-xs font-medium">Select a move to view game review insights</p>
      </div>
    );
  }

  const badge = getBadgeColor(analysis.classification);
  const cls = analysis.classification.toUpperCase();
  const evalAfterStr =
    analysis.eval_after > 0
      ? `+${analysis.eval_after.toFixed(1)}`
      : analysis.eval_after.toFixed(1);

  return (
    <div className="w-full bg-[#262522] border border-[#363430] rounded-xl p-3 md:p-4 flex flex-col gap-3 text-[#e0deda] shadow-md transition-all">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span className={`shrink-0 text-xs font-extrabold px-2 py-0.5 rounded ${badge.bg}`}>{badge.label}</span>
          <span className={`font-bold text-base truncate ${TITLE_COLOR[cls] ?? "text-white"}`}>
            {analysis.move_san} {TITLE[cls] ?? ""}
          </span>
        </div>
        <span className="font-mono text-xs bg-[#1b1a17] border border-[#363430] rounded px-2 py-0.5 text-white shrink-0">{evalAfterStr}</span>
      </div>

      {/* Main Single Concise Narrative Explanation */}
      <div className="bg-[#1b1a17] rounded-lg border border-[#363430] p-3 h-36 overflow-y-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {aiWaiting ? (
          <div className="flex items-center gap-2.5 text-sm text-[#a8a6a2] py-1">
            <span className="h-4 w-4 rounded-full border-2 border-[#81b64c] border-t-transparent animate-spin" />
            Coach is thinking...
          </div>
        ) : (
          <>
            <p className="text-[15px] text-[#f1f1f1] leading-relaxed font-sans">
              {analysis.explanation}
            </p>
            {analysis.explanation_source === "llm" ? (
              <span className="inline-block mt-2 text-[10px] font-bold uppercase tracking-wider text-[#81b64c] bg-[#81b64c]/10 border border-[#81b64c]/30 px-1.5 py-0.5 rounded">AI</span>
            ) : onExplain ? (
              <button
                onClick={onExplain}
                disabled={explainState === "loading"}
                className="mt-2 text-xs font-bold px-2.5 py-1 rounded-lg bg-[#81b64c]/15 text-[#81b64c] border border-[#81b64c]/40 hover:bg-[#81b64c]/25 disabled:opacity-50 transition"
              >
                {explainState === "loading" ? "Thinking..." : explainState === "failed" ? "AI unavailable, retry" : "Explain with AI"}
              </button>
            ) : null}
          </>
        )}
      </div>
    </div>
  );
}
