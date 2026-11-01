"use client";

import React, { useState } from "react";
import { MoveAnalysis } from "../lib/api";
import { getBadgeColor } from "./MoveList";

interface ExplanationPanelProps {
  analysis: MoveAnalysis | null;
  playerLevel?: string;
  onPlayerLevelChange?: (level: string) => void;
  useLlm?: boolean;
  onToggleLlm?: (useLlm: boolean) => void;
  apiKey?: string;
  onApiKeyChange?: (key: string) => void;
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
  playerLevel = "intermediate",
  onPlayerLevelChange,
  useLlm = false,
  onToggleLlm,
  apiKey = "",
  onApiKeyChange,
  onExplain,
  explainState,
  aiWaiting = false,
}: ExplanationPanelProps): React.JSX.Element {
  const [showSettings, setShowSettings] = useState(false);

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

  // Check if there is an alternative move that is distinct from the played move
  const isSuboptimal = ["BLUNDER", "MISTAKE", "INACCURACY"].includes(
    analysis.classification.toUpperCase()
  );
  const isDistinctAlternative =
    Boolean(analysis.best_move) &&
    analysis.best_move.trim().toLowerCase() !== analysis.move_san.trim().toLowerCase() &&
    analysis.best_move.trim().toLowerCase() !== analysis.move_uci.trim().toLowerCase() &&
    analysis.best_move !== "?";

  // Identify any tactical motif tag
  const topConcept = analysis.concepts_matched?.[0];
  const conceptTag =
    topConcept && topConcept.concept_id !== "fallback"
      ? topConcept.concept_id.replace(/_/g, " ").toUpperCase()
      : null;

  return (
    <div className="w-full bg-[#262522] border border-[#363430] rounded-xl p-3 md:p-4 flex flex-col gap-3 text-[#e0deda] shadow-md transition-all">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span className={`shrink-0 text-xs font-extrabold px-2 py-0.5 rounded ${badge.bg}`}>{badge.label}</span>
          <span className={`font-bold text-base truncate ${TITLE_COLOR[cls] ?? "text-white"}`}>
            {analysis.move_san} {TITLE[cls] ?? ""}
          </span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <span className="font-mono text-xs bg-[#1b1a17] border border-[#363430] rounded px-2 py-0.5 text-white">{evalAfterStr}</span>
          <button
            onClick={() => setShowSettings(!showSettings)}
            className="text-[#a8a6a2] hover:text-white p-1 rounded hover:bg-[#363430] transition text-xs"
            title="Analysis Settings"
          >
            ⚙️
          </button>
        </div>
      </div>
      {conceptTag && (
        <span className="self-start text-[10px] uppercase font-bold tracking-wider bg-[#1b1a17] text-[#81b64c] px-2 py-0.5 rounded border border-[#363430]">
          {conceptTag}
        </span>
      )}

      {/* Settings Drawer (Player Level) */}
      {showSettings && (
        <div className="bg-[#1b1a17] border border-[#363430] p-3 rounded-lg flex flex-col gap-2 text-xs">
          <div className="flex items-center justify-between">
            <span className="text-[#a8a6a2] font-semibold">Coaching Level:</span>
            <div className="flex gap-1">
              {(["beginner", "intermediate", "advanced"] as const).map((lvl) => (
                <button
                  key={lvl}
                  onClick={() => onPlayerLevelChange?.(lvl)}
                  className={`px-2 py-0.5 rounded capitalize transition font-bold text-xs ${
                    playerLevel === lvl
                      ? "bg-[#81b64c] text-white"
                      : "bg-[#262522] text-[#a8a6a2] hover:text-white border border-[#363430]"
                  }`}
                >
                  {lvl}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Main Single Concise Narrative Explanation */}
      <div className="bg-[#1b1a17] p-3.5 rounded-lg border border-[#363430]">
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

      {/* Best line from here */}
      {Boolean(analysis.continuation_san) && (
        <div className="bg-[#1b1a17] p-3 rounded-lg border border-[#363430] flex flex-col gap-1.5">
          <span className="text-[10px] uppercase font-bold tracking-wider text-[#a8a6a2]">
            Best line from here
          </span>
          <p className="font-mono text-sm text-white leading-relaxed">{analysis.continuation_san}</p>
        </div>
      )}

      {/* Recommended Alternative Move Chip (if distinct best move exists) */}
      {isDistinctAlternative && (
        <div className="bg-[#1b2518] border border-[#3a5227] rounded-lg p-3 flex flex-col gap-1.5 text-xs">
          <div className="flex items-center gap-2">
            <span className="text-[#81b64c] font-bold uppercase tracking-wider text-[11px]">
              Better:
            </span>
            <span className="font-mono font-extrabold text-white bg-[#81b64c] px-2 py-0.5 rounded shadow-sm">
              {analysis.best_move}
            </span>
          </div>
          {analysis.best_move_explanation && (
            <p className="text-[#c8dec0] text-xs font-medium leading-relaxed">
              <span className="font-semibold text-[#81b64c]">Why {analysis.best_move}:</span>{" "}
              {analysis.best_move_explanation}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
