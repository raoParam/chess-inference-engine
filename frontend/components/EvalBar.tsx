"use client";

import React, { useEffect, useState } from "react";
import { formatPawns } from "@/lib/engine/format";

interface EvalBarProps {
  evalBefore?: number;
  evalAfter?: number;
  evaluation?: number;
  classification?: string;
  pending?: boolean;
  orientation?: "horizontal" | "vertical";
  fen?: string;
  gameResult?: string;
  liveMate?: number | null;
  continuation?: string[];
}

export default function EvalBar({
  evalAfter,
  evaluation,
  classification,
  pending = false,
  orientation = "vertical",
  fen,
  gameResult,
  liveMate,
  continuation,
}: EvalBarProps): React.JSX.Element {
  const currentEval = evalAfter !== undefined ? evalAfter : evaluation ?? 0;
  const [flash, setFlash] = useState(false);

  useEffect(() => {
    if (classification === "BLUNDER") {
      setFlash(true);
      const t = setTimeout(() => setFlash(false), 800);
      return () => clearTimeout(t);
    }
  }, [currentEval, classification]);

  const label = formatPawns(currentEval, fen, gameResult, liveMate, continuation);

  let whitePct: number;
  if (label === "1-0") {
    whitePct = 100;
  } else if (label === "0-1") {
    whitePct = 0;
  } else if (label === "1/2-1/2") {
    whitePct = 50;
  } else if (label.startsWith("M")) {
    whitePct = 100;
  } else if (label.startsWith("-M")) {
    whitePct = 0;
  } else {
    const clamped = Math.max(-5, Math.min(5, currentEval));
    whitePct = 50 + (clamped / 5) * 50;
  }

  const whiteLeads = label === "1-0" ? true : label === "0-1" ? false : label === "1/2-1/2" ? true : currentEval >= 0;
  const horizontal = orientation === "horizontal";

  return (
    <div
      className={`relative overflow-hidden rounded-md border bg-[#1b1a17] shadow-xl transition-colors duration-300 flex ${
        horizontal ? "w-full h-5 flex-row" : "w-7 self-stretch flex-col-reverse"
      } ${flash ? "border-[#fa412d] ring-2 ring-[#fa412d]/50" : "border-[#363430]"} ${
        pending ? "opacity-60 animate-pulse" : ""
      }`}
    >
      <div
        className="bg-gradient-to-r from-white to-[#f0f0ea] transition-[width,height] duration-300 ease-[cubic-bezier(0.25,1,0.5,1)] motion-reduce:transition-none"
        style={horizontal ? { width: `${whitePct}%`, height: "100%" } : { height: `${whitePct}%`, width: "100%" }}
      />
      <span
        className={`absolute text-[10px] font-mono font-extrabold px-1 rounded transition-all duration-200 select-none ${
          horizontal
            ? `top-1/2 -translate-y-1/2 ${whiteLeads ? "left-1 text-[#161512]" : "right-1 text-white"}`
            : `left-1/2 -translate-x-1/2 ${whiteLeads ? "bottom-1 text-[#161512]" : "top-1 text-white"}`
        }`}
      >
        {label}
      </span>
    </div>
  );
}
