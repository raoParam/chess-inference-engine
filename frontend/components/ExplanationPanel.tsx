"use client";

import React, { useState } from "react";
import { MoveAnalysis } from "../lib/api";
import LessonCard from "./LessonCard";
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
      <div className="w-full bg-[#262522] border border-[#363430] rounded-xl p-8 flex flex-col items-center justify-center text-center h-[520px] shadow-lg">
        <span className="text-4xl mb-3">♟️</span>
        <h3 className="text-base font-bold text-white mb-1">
          No Move Selected
        </h3>
        <p className="text-xs text-[#a8a6a2] max-w-xs">
          Select any move from the move list or use arrow keys to view coaching insights.
        </p>
      </div>
    );
  }

  const badge = getBadgeColor(analysis.classification);
  const evalBeforeStr = analysis.eval_before > 0 ? `+${analysis.eval_before.toFixed(1)}` : analysis.eval_before.toFixed(1);
  const evalAfterStr = analysis.eval_after > 0 ? `+${analysis.eval_after.toFixed(1)}` : analysis.eval_after.toFixed(1);
  const deltaStr = analysis.eval_delta > 0 ? `+${analysis.eval_delta.toFixed(1)}` : analysis.eval_delta.toFixed(1);

  // Derive "What Changed" bullet list from PositionDelta
  const delta = analysis.position_delta;
  const whatChangedFacts: string[] = [];

  if (delta) {
    if (delta.moved_piece_attacked && delta.new_attackers_on_moved_piece.length > 0) {
      const attackerName = delta.new_attackers_on_moved_piece[0].replace(/_/g, " ");
      whatChangedFacts.push(`${delta.piece_moved} on ${delta.to_square} is attacked by ${attackerName}.`);
    }
    if (delta.moved_piece_defender_count_after === 0 && delta.moved_piece_attacked) {
      whatChangedFacts.push(`The ${delta.piece_moved} has 0 defenders on ${delta.to_square}.`);
    }
    if (delta.captured_piece) {
      whatChangedFacts.push(`Captured enemy ${delta.captured_piece} on ${delta.to_square}.`);
    }
    if (delta.pieces_losing_defenders && delta.pieces_losing_defenders.length > 0) {
      const p = delta.pieces_losing_defenders[0];
      whatChangedFacts.push(`Friendly ${p.piece} on ${p.square} lost protection.`);
    }
    if (delta.forks_created && delta.forks_created.length > 0) {
      whatChangedFacts.push(`Created a double attack (fork) from ${delta.to_square}.`);
    }
    if (delta.pins_created && delta.pins_created.length > 0) {
      whatChangedFacts.push(`Established a tactical pin along the line.`);
    }
    if (delta.is_check) {
      whatChangedFacts.push(`Move delivers check to the enemy king.`);
    }
    if (delta.is_castling) {
      whatChangedFacts.push(`Castling safely coordinates king and rooks.`);
    }
  }

  if (whatChangedFacts.length === 0) {
    whatChangedFacts.push(`${delta?.piece_moved || "Piece"} moved from ${delta?.from_square || "?"} to ${delta?.to_square || "?"}.`);
  }

  return (
    <div className="w-full bg-[#262522] border border-[#363430] rounded-xl p-5 flex flex-col gap-4 text-[#e0deda] shadow-lg h-[520px] overflow-y-auto">
      {/* Top Bar: Move, Classification Badge & Settings */}
      <div className="flex items-center justify-between border-b border-[#363430] pb-3">
        <div className="flex items-center gap-3">
          <span
            className={`text-xs font-bold px-2.5 py-0.5 rounded shadow uppercase tracking-wider ${badge.bg}`}
          >
            {analysis.classification}
          </span>
          <span className="font-mono text-2xl font-bold tracking-tight text-white">
            {analysis.move_san}
          </span>
          <span className="text-xs text-[#797774] font-mono font-medium">
            ({analysis.explanation_source === "llm" ? "Claude AI" : "Rule Engine"})
          </span>
        </div>

        <div className="flex items-center gap-3">
          {/* Eval Shift */}
          <div className="text-xs font-mono bg-[#1b1a17] border border-[#363430] px-2.5 py-1 rounded">
            <span className="text-[#a8a6a2]">{evalBeforeStr}</span>
            <span className="text-[#797774] mx-1.5">→</span>
            <span
              className={
                analysis.eval_delta < -0.5
                  ? "text-[#fa412d] font-bold"
                  : analysis.eval_delta > 0.5
                  ? "text-[#81b64c] font-bold"
                  : "text-white"
              }
            >
              {evalAfterStr}
            </span>
            <span className="text-[11px] text-[#797774] ml-1.5">({deltaStr})</span>
          </div>

          <button
            onClick={() => setShowSettings(!showSettings)}
            className="text-[#a8a6a2] hover:text-white text-sm p-1 rounded hover:bg-[#363430] transition"
            title="Settings"
          >
            ⚙️
          </button>
        </div>
      </div>

      {/* Settings Drawer (Player Level & LLM) */}
      {showSettings && (
        <div className="bg-[#1b1a17] border border-[#363430] p-3 rounded-lg flex flex-col gap-2.5 text-xs">
          <div className="flex items-center justify-between">
            <span className="text-[#a8a6a2] font-semibold">Player Level:</span>
            <div className="flex gap-1">
              {(["beginner", "intermediate", "advanced"] as const).map((lvl) => (
                <button
                  key={lvl}
                  onClick={() => onPlayerLevelChange?.(lvl)}
                  className={`px-2.5 py-0.5 rounded capitalize transition font-bold ${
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
              <label className="flex items-center gap-2 cursor-pointer text-[#c3c1be] font-medium">
                <input
                  type="checkbox"
                  checked={useLlm}
                  onChange={(e) => onToggleLlm(e.target.checked)}
                  className="rounded bg-[#262522] border-[#363430] text-[#81b64c] focus:ring-0 accent-[#81b64c]"
                />
                Enable Claude AI Coach
              </label>
              {useLlm && onApiKeyChange && (
                <input
                  type="password"
                  placeholder="Anthropic API Key"
                  value={apiKey}
                  onChange={(e) => onApiKeyChange(e.target.value)}
                  className="bg-[#262522] border border-[#363430] text-white px-2 py-0.5 rounded w-36 text-[11px] focus:outline-none focus:border-[#81b64c]"
                />
              )}
            </div>
          )}
        </div>
      )}

      {/* Section 1: What Changed? */}
      <div>
        <h4 className="text-xs uppercase tracking-wider text-[#a8a6a2] font-bold mb-1.5 flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-[#81b64c]"></span>
          What Changed?
        </h4>
        <ul className="space-y-1 pl-4 list-disc text-sm text-[#e0deda]">
          {whatChangedFacts.map((fact, idx) => (
            <li key={idx} className="leading-snug">
              {fact}
            </li>
          ))}
        </ul>
      </div>

      {/* Section 2: Why It Matters */}
      <div>
        <h4 className="text-xs uppercase tracking-wider text-[#a8a6a2] font-bold mb-1.5 flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-[#81b64c]"></span>
          Why It Matters
        </h4>
        <p className="text-sm text-[#f1f1f1] leading-relaxed bg-[#1b1a17] p-3 rounded-lg border border-[#363430]">
          {analysis.explanation}
        </p>
      </div>

      {/* Section 3: Better Move Recommendation */}
      {analysis.best_move && (
        <div className="bg-[#1f2b1c] border border-[#3d5e28] rounded-lg p-3">
          <div className="text-xs uppercase tracking-wider text-[#81b64c] font-bold mb-1 flex items-center gap-2">
            <span>Recommended Alternative:</span>
            <span className="font-mono text-sm text-white font-extrabold bg-[#81b64c] px-2 py-0.5 rounded shadow-sm">
              {analysis.best_move}
            </span>
          </div>
          <p className="text-xs text-[#d8ebd0] mt-1 font-medium">
            {analysis.best_move_explanation}
          </p>
        </div>
      )}

      {/* Section 4: Actionable Lesson */}
      <LessonCard lesson={analysis.lesson} />

      {/* Section 5: Collapsible Causal Reasoning Chain */}
      {analysis.reasoning_chain && analysis.reasoning_chain.length > 0 && (
        <details className="text-xs text-[#a8a6a2] group bg-[#1b1a17] p-2.5 rounded-lg border border-[#363430]">
          <summary className="cursor-pointer font-bold text-[#c3c1be] hover:text-[#81b64c] transition flex items-center justify-between">
            <span>Causal Reasoning Chain</span>
            <span className="text-[10px] bg-[#262522] px-1.5 py-0.5 rounded text-[#a8a6a2] border border-[#363430]">
              {analysis.reasoning_chain.length} steps
            </span>
          </summary>
          <ol className="mt-2.5 space-y-1.5 pl-4 list-decimal text-[#e0deda] font-sans">
            {analysis.reasoning_chain.map((step, idx) => (
              <li key={idx} className="leading-snug">
                {step}
              </li>
            ))}
          </ol>
        </details>
      )}
    </div>
  );
}
