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
}

export default function EvalBar({
  evalAfter,
  evaluation,
  classification,
  pending = false,
  orientation = "vertical",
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

  const clamped = Math.max(-5, Math.min(5, currentEval));
  const whitePct = 50 + (clamped / 5) * 50;
  const label = formatPawns(currentEval);
  const whiteLeads = currentEval >= 0;
  const horizontal = orientation === "horizontal";

  return (
    <div
      className={`relative overflow-hidden rounded-md border bg-[#1b1a17] shadow-xl transition-all duration-300 flex ${
        horizontal ? "w-full h-5 flex-row" : "w-7 self-stretch flex-col-reverse"
      } ${flash ? "border-[#fa412d] ring-2 ring-[#fa412d]/50" : "border-[#363430]"} ${
        pending ? "opacity-60 animate-pulse" : ""
      }`}
    >
      <div
        className="bg-white transition-all duration-500 ease-out"
        style={horizontal ? { width: `${whitePct}%`, height: "100%" } : { height: `${whitePct}%`, width: "100%" }}
      />
      <span
        className={`absolute text-[10px] font-mono font-extrabold px-1 rounded ${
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
