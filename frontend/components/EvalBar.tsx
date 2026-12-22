"use client";

import React from "react";
import { evaluationPercentage, formatPawns } from "@/lib/engine/format";

interface EvalBarProps {
  evalBefore?: number;
  evalAfter?: number;
  evaluation?: number;
  classification?: string;
  pending?: boolean;
  orientation?: "horizontal" | "vertical";
  boardOrientation?: "white" | "black";
  fen?: string;
  liveMate?: number | null;
  continuation?: string[];
}

export default function EvalBar({
  evalAfter,
  evaluation,
  pending = false,
  orientation = "vertical",
  boardOrientation = "white",
  fen,
  liveMate,
  continuation,
}: EvalBarProps): React.JSX.Element {
  const currentEval = evalAfter !== undefined ? evalAfter : evaluation ?? 0;
  const label = formatPawns(currentEval, fen, liveMate, continuation);
  const whitePct = evaluationPercentage(currentEval, label);
  const whiteLeads = whitePct >= 50;
  const horizontal = orientation === "horizontal";
  const isFlipped = boardOrientation === "black";

  // Position label on the side of the leading player with high contrast
  let labelPositionClass = "";
  if (horizontal) {
    if (!isFlipped) {
      labelPositionClass = whiteLeads
        ? "left-2 text-[#161512]"
        : "right-2 text-white";
    } else {
      labelPositionClass = whiteLeads
        ? "right-2 text-[#161512]"
        : "left-2 text-white";
    }
  } else {
    if (!isFlipped) {
      labelPositionClass = whiteLeads
        ? "bottom-1.5 text-[#161512]"
        : "top-1.5 text-white";
    } else {
      labelPositionClass = whiteLeads
        ? "top-1.5 text-[#161512]"
        : "bottom-1.5 text-white";
    }
  }

  return (
    <div
      className={`relative overflow-hidden rounded-md border bg-[#1b1a17] shadow-lg transition-colors duration-300 flex ${
        horizontal ? "w-full h-5 flex-row" : "w-8 shrink-0 self-stretch flex-col"
      } border-[#363430] ${pending ? "opacity-70" : ""}`}
      role="meter" aria-label={`Evaluation ${label}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(whitePct)}
    >
      {/* White bar fill */}
      <div
        className="bg-[#f0f0ea] transition-[width,height] duration-350 ease-[cubic-bezier(0.25,1,0.5,1)] motion-reduce:transition-none absolute"
        style={horizontal
          ? { width: `${whitePct}%`, top: 0, bottom: 0, left: isFlipped ? "auto" : 0, right: isFlipped ? 0 : "auto" }
          : { height: `${whitePct}%`, left: 0, right: 0, top: isFlipped ? 0 : "auto", bottom: isFlipped ? "auto" : 0 }}
      />

      {/* Numeric score label */}
      <span
        className={`absolute ${horizontal ? "top-1/2 -translate-y-1/2" : "left-1/2 -translate-x-1/2"} text-[10px] font-mono font-black tracking-tighter tabular-nums select-none whitespace-nowrap z-10 transition-all duration-200 ${labelPositionClass}`}
      >
        {label}
      </span>
    </div>
  );
}
