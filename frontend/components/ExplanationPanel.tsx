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
}

export default function ExplanationPanel({
  analysis,
  playerLevel = "intermediate",
  onPlayerLevelChange,
  useLlm = false,
  onToggleLlm,
  apiKey = "",
  onApiKeyChange,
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
  const evalBeforeStr =
    analysis.eval_before > 0
      ? `+${analysis.eval_before.toFixed(1)}`
      : analysis.eval_before.toFixed(1);
  const evalAfterStr =
    analysis.eval_after > 0
      ? `+${analysis.eval_after.toFixed(1)}`
      : analysis.eval_after.toFixed(1);
  const deltaVal = analysis.eval_delta;
  const deltaStr = deltaVal > 0 ? `+${deltaVal.toFixed(1)}` : deltaVal.toFixed(1);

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
    <div className="w-full bg-[#262522] border border-[#363430] rounded-xl p-4 flex flex-col gap-3 text-[#e0deda] shadow-md transition-all">
      {/* Header: Move + Classification + Evaluation Transition */}
      <div className="flex items-center justify-between border-b border-[#363430] pb-2.5">
        <div className="flex items-center gap-2.5">
          <span
            className={`text-xs font-extrabold px-2.5 py-0.5 rounded shadow-sm tracking-wide ${badge.bg}`}
          >
            {analysis.classification} {badge.label}
          </span>
          <span className="font-mono text-xl font-bold tracking-tight text-white">
            {analysis.move_san}
          </span>
          {conceptTag && (
            <span className="text-[10px] uppercase font-bold tracking-wider bg-[#1b1a17] text-[#81b64c] px-2 py-0.5 rounded border border-[#363430]">
              {conceptTag}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {/* Eval Shift */}
          <div className="text-xs font-mono bg-[#1b1a17] border border-[#363430] px-2 py-0.5 rounded flex items-center gap-1.5">
            <span className="text-[#a8a6a2]">{evalBeforeStr}</span>
            <span className="text-[#797774] text-[10px]">&rarr;</span>
            <span
              className={
                deltaVal < -0.5
                  ? "text-[#fa412d] font-bold"
                  : deltaVal > 0.5
                  ? "text-[#81b64c] font-bold"
                  : "text-white font-semibold"
              }
            >
              {evalAfterStr}
            </span>
            <span className="text-[10px] text-[#797774]">({deltaStr})</span>
          </div>

          <button
            onClick={() => setShowSettings(!showSettings)}
            className="text-[#a8a6a2] hover:text-white p-1 rounded hover:bg-[#363430] transition text-xs"
            title="Analysis Settings"
          >
            ⚙️
          </button>
        </div>
      </div>

      {/* Settings Drawer (Player Level & LLM) */}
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

          {onToggleLlm && (
            <div className="flex items-center justify-between pt-2 border-t border-[#363430]">
              <label className="flex items-center gap-2 cursor-pointer text-[#c3c1be] font-medium text-xs">
                <input
                  type="checkbox"
                  checked={useLlm}
                  onChange={(e) => onToggleLlm(e.target.checked)}
                  className="rounded bg-[#262522] border-[#363430] text-[#81b64c] focus:ring-0 accent-[#81b64c]"
                />
                Claude AI Coach
              </label>
              {useLlm && onApiKeyChange && (
                <input
                  type="password"
                  placeholder="Anthropic API Key"
                  value={apiKey}
                  onChange={(e) => onApiKeyChange(e.target.value)}
                  className="bg-[#262522] border border-[#363430] text-white px-2 py-0.5 rounded w-32 text-[10px] focus:outline-none focus:border-[#81b64c]"
                />
              )}
            </div>
          )}
        </div>
      )}

      {/* Main Single Concise Narrative Explanation */}
      <div className="bg-[#1b1a17] p-3.5 rounded-lg border border-[#363430]">
        <p className="text-sm text-[#f1f1f1] leading-relaxed font-sans">
          {analysis.explanation}
        </p>
      </div>

      {/* Engine Line (Continuation) */}
      {analysis.continuation && analysis.continuation.length > 0 && (
        <div className="bg-[#1b1a17] p-3 rounded-lg border border-[#363430] flex flex-col gap-1.5">
          <span className="text-[10px] uppercase font-bold tracking-wider text-[#a8a6a2]">
            Engine Line
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            {analysis.continuation.map((move, idx) => (
              <span
                key={idx}
                className="font-mono text-xs bg-[#262522] text-[#e0deda] border border-[#363430] px-2 py-0.5 rounded shadow-sm flex items-center gap-1"
              >
                <span className="text-[#797774] text-[10px]">{idx + 1}.</span>
                <span className="font-semibold text-white">{move}</span>
              </span>
            ))}
          </div>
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
