"use client";

import React from "react";
import { MoveAnalysis } from "../lib/api";
import { formatPawns } from "@/lib/engine/format";
import { CLASSIFICATION_CONFIG, getBadgeColor } from "@/lib/constants/chessTokens";

interface ExplanationPanelProps {
  analysis: MoveAnalysis | null;
  onExplain?: () => void;
  explainState?: "not_requested" | "loading" | "completed" | "error" | "done" | "failed";
  aiWaiting?: boolean;
  emptyText?: string;
  fen?: string;
  gameResult?: string;
  liveMate?: number | null;
  errorMessage?: string;
}

export default function ExplanationPanel({
  analysis,
  onExplain,
  explainState,
  aiWaiting = false,
  emptyText = "Select a move",
  fen,
  gameResult,
  liveMate,
  errorMessage,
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
  const cls = analysis.classification ? analysis.classification.toUpperCase() : "GOOD";
  const isLoading = aiWaiting || explainState === "loading";
  const isFailed = explainState === "error" || explainState === "failed";
  const isDone = explainState === "completed" || explainState === "done" || analysis.explanation_source === "llm";
  const hasExplanation = isDone && Boolean(analysis.explanation);

  return (
    <div className="h-full w-full flex items-center gap-2.5">
      {/* Explanation Box (Card) */}
      <div className="flex-1 min-w-0 h-full bg-[#262522] border border-[#363430] rounded-xl p-2.5 flex flex-col overflow-hidden text-[#e0deda]">
        {isLoading ? (
          // 1. While analyzing / waiting for response: Spinner inside explanation box
          <div className="h-full flex flex-col items-center justify-center gap-2 animate-in fade-in duration-150">
            <span className="h-7 w-7 rounded-full border-[2.5px] border-[#81b64c] border-t-transparent animate-spin shrink-0" />
            <span className="text-[11px] font-semibold text-[#a8a6a2] tracking-wide animate-pulse">
              Coach is analyzing...
            </span>
          </div>
        ) : hasExplanation ? (
          // 2. When explanation has arrived: Header at top, explanation scrollable below
          <div className="flex flex-col h-full animate-in fade-in duration-200">
            <div className="flex items-center justify-between gap-1.5 shrink-0 pb-1 border-b border-[#363430]/40">
              <div className="flex items-center gap-1.5 min-w-0">
                <span className={`shrink-0 text-[10px] font-extrabold px-1.5 py-0.5 rounded ${badge.bg}`}>
                  {badge.label}
                </span>
                <span className={`text-[length:clamp(12px,1.7dvh,14px)] font-bold truncate ${CLASSIFICATION_CONFIG[cls]?.titleColor ?? "text-white"}`}>
                  {analysis.move_san} {CLASSIFICATION_CONFIG[cls]?.title ?? ""}
                </span>
              </div>
              <span className="font-mono text-[11px] bg-[#1b1a17] border border-[#363430] rounded px-1.5 py-0.5 text-white shrink-0">
                {formatPawns(analysis.eval_after, fen, gameResult, liveMate, analysis.continuation)}
              </span>
            </div>

            <div className="flex-1 min-h-0 overflow-y-auto text-[length:clamp(12px,1.6dvh,14px)] leading-snug text-[#f1f1f1] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden pt-1.5 pr-0.5">
              <p>{analysis.explanation}</p>
            </div>
          </div>
        ) : isFailed ? (
          // 3. When explanation failed to generate
          <div className="h-full flex flex-col items-center justify-center text-center gap-1 px-2 animate-in fade-in duration-150">
            <span className="text-xs text-[#fa412d] font-semibold">Could not generate coaching explanation</span>
            <span className="text-[11px] text-[#a8a6a2]">
              {errorMessage || "Click Retry to try again"}
            </span>
          </div>
        ) : (
          // 4. Initial state before clicking explain: Move summary in center of box
          <div className="h-full flex flex-col items-center justify-center text-center gap-1.5 px-2 animate-in fade-in duration-150">
            <div className="flex items-center justify-center gap-1.5 flex-wrap">
              <span className={`text-[11px] font-extrabold px-1.5 py-0.5 rounded ${badge.bg}`}>
                {badge.label}
              </span>
              <span className={`text-[length:clamp(14px,2dvh,16px)] font-bold ${CLASSIFICATION_CONFIG[cls]?.titleColor ?? "text-white"}`}>
                {analysis.move_san || "Move"} {CLASSIFICATION_CONFIG[cls]?.title ?? ""}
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
          // Independent per-move explanation loading state
          <button
            disabled
            className="text-[#727a6f] text-[11px] font-semibold tracking-wide py-0.5 opacity-50 cursor-not-allowed select-none flex items-center gap-1"
            title="Explanation in progress"
          >
            <span className="h-2.5 w-2.5 rounded-full border border-[#81b64c] border-t-transparent animate-spin" />
            <span>Explaining...</span>
          </button>
        ) : isDone ? (
          <button
            disabled
            className="text-[#81b64c] text-[12px] font-bold tracking-wide py-0.5 cursor-default"
            title="Explanation completed"
          >
            Explained
          </button>
        ) : isFailed && onExplain ? (
          <button
            onClick={onExplain}
            className="text-[#fa412d] hover:text-[#ff6b5c] text-[12px] font-bold tracking-wide py-0.5 transition active:scale-95 leading-none cursor-pointer"
          >
            Retry
          </button>
        ) : !hasExplanation && onExplain && analysis.move_san ? (
          <button
            onClick={onExplain}
            className="text-[#81b64c] hover:text-[#9fe258] text-[12px] font-black tracking-wide py-0.5 transition active:scale-95 leading-none cursor-pointer"
          >
            Explain
          </button>
        ) : null}
      </div>
    </div>
  );
}
