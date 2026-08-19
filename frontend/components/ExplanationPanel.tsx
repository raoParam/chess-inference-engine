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
      <div className="w-full bg-slate-900 border border-slate-800 rounded-xl p-8 flex flex-col items-center justify-center text-center h-[520px] shadow-lg">
        <span className="text-4xl mb-3">♟️</span>
        <h3 className="text-lg font-semibold text-slate-200 mb-1">
          No Move Selected
        </h3>
        <p className="text-sm text-slate-400 max-w-xs">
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
    <div className="w-full bg-slate-900 border border-slate-800 rounded-xl p-5 flex flex-col gap-4 text-slate-100 shadow-lg h-[520px] overflow-y-auto">
      {/* Top Bar: Move, Classification Badge & Settings */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-3">
        <div className="flex items-center gap-3">
          <span
            className={`text-xs font-bold px-2.5 py-1 rounded shadow uppercase tracking-wider ${badge.bg}`}
          >
            {analysis.classification}
          </span>
          <span className="font-mono text-2xl font-bold tracking-tight">
            {analysis.move_san}
          </span>
          <span className="text-xs text-slate-500 font-mono">
            ({analysis.explanation_source === "llm" ? "Claude AI" : "Rule Engine"})
          </span>
        </div>

        <div className="flex items-center gap-3">
          {/* Eval Shift */}
          <div className="text-sm font-mono bg-slate-950/70 border border-slate-800 px-2.5 py-1 rounded">
            <span className="text-slate-400">{evalBeforeStr}</span>
            <span className="text-slate-500 mx-1.5">→</span>
            <span
              className={
                analysis.eval_delta < -0.5
                  ? "text-red-400 font-bold"
                  : analysis.eval_delta > 0.5
                  ? "text-emerald-400 font-bold"
                  : "text-slate-200"
              }
            >
              {evalAfterStr}
            </span>
            <span className="text-xs text-slate-500 ml-1.5">({deltaStr})</span>
          </div>

          <button
            onClick={() => setShowSettings(!showSettings)}
            className="text-slate-400 hover:text-slate-200 text-sm p-1 rounded hover:bg-slate-800 transition"
            title="Settings"
          >
            ⚙️
          </button>
        </div>
      </div>

      {/* Settings Drawer (Player Level & LLM) */}
      {showSettings && (
        <div className="bg-slate-950/90 border border-slate-800 p-3 rounded-lg flex flex-col gap-2.5 text-xs">
          <div className="flex items-center justify-between">
            <span className="text-slate-400 font-medium">Player Level:</span>
            <div className="flex gap-1">
              {(["beginner", "intermediate", "advanced"] as const).map((lvl) => (
                <button
                  key={lvl}
                  onClick={() => onPlayerLevelChange?.(lvl)}
                  className={`px-2 py-0.5 rounded capitalize transition ${
                    playerLevel === lvl
                      ? "bg-indigo-600 text-white font-bold"
                      : "bg-slate-800 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {lvl}
                </button>
              ))}
            </div>
          </div>

          {onToggleLlm && (
            <div className="flex items-center justify-between pt-2 border-t border-slate-800/80">
              <label className="flex items-center gap-2 cursor-pointer text-slate-300">
                <input
                  type="checkbox"
                  checked={useLlm}
                  onChange={(e) => onToggleLlm(e.target.checked)}
                  className="rounded bg-slate-800 border-slate-700 text-indigo-600 focus:ring-0"
                />
                Enable Claude AI Coach
              </label>
              {useLlm && onApiKeyChange && (
                <input
                  type="password"
                  placeholder="Anthropic API Key"
                  value={apiKey}
                  onChange={(e) => onApiKeyChange(e.target.value)}
                  className="bg-slate-900 border border-slate-700 text-slate-200 px-2 py-0.5 rounded w-36 text-[11px] focus:outline-none focus:border-indigo-500"
                />
              )}
            </div>
          )}
        </div>
      )}

      {/* Section 1: What Changed? */}
      <div>
        <h4 className="text-xs uppercase tracking-wider text-slate-400 font-bold mb-1.5 flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-indigo-400"></span>
          What Changed?
        </h4>
        <ul className="space-y-1 pl-4 list-disc text-sm text-slate-300">
          {whatChangedFacts.map((fact, idx) => (
            <li key={idx} className="leading-snug">
              {fact}
            </li>
          ))}
        </ul>
      </div>

      {/* Section 2: Why It Matters */}
      <div>
        <h4 className="text-xs uppercase tracking-wider text-slate-400 font-bold mb-1.5 flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
          Why It Matters
        </h4>
        <p className="text-sm text-slate-200 leading-relaxed bg-slate-950/40 p-2.5 rounded-lg border border-slate-800/60">
          {analysis.explanation}
        </p>
      </div>

      {/* Section 3: Better Move Recommendation */}
      {analysis.best_move && (
        <div className="bg-emerald-950/30 border border-emerald-500/30 rounded-lg p-3">
          <div className="text-xs uppercase tracking-wider text-emerald-400 font-bold mb-0.5 flex items-center gap-2">
            <span>Recommended Alternative:</span>
            <span className="font-mono text-sm text-emerald-300 font-extrabold bg-emerald-900/50 px-2 py-0.5 rounded border border-emerald-500/40">
              {analysis.best_move}
            </span>
          </div>
          <p className="text-xs text-emerald-100/90 mt-1">
            {analysis.best_move_explanation}
          </p>
        </div>
      )}

      {/* Section 4: Actionable Lesson */}
      <LessonCard lesson={analysis.lesson} />

      {/* Section 5: Collapsible Causal Reasoning Chain */}
      {analysis.reasoning_chain && analysis.reasoning_chain.length > 0 && (
        <details className="text-xs text-slate-400 group bg-slate-950/60 p-2.5 rounded-lg border border-slate-800/60">
          <summary className="cursor-pointer font-semibold text-slate-300 hover:text-indigo-300 transition flex items-center justify-between">
            <span>Causal Reasoning Chain</span>
            <span className="text-[10px] bg-slate-800 px-1.5 py-0.5 rounded text-slate-400">
              {analysis.reasoning_chain.length} steps
            </span>
          </summary>
          <ol className="mt-2.5 space-y-1.5 pl-4 list-decimal text-slate-300 font-sans">
            {analysis.reasoning_chain.map((step, idx) => (
              <li key={idx} className="leading-snug text-slate-300">
                {step}
              </li>
            ))}
          </ol>
        </details>
      )}
    </div>
  );
}
