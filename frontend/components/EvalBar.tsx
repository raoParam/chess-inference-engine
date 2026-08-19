"use client";

import React, { useEffect, useState } from "react";

interface EvalBarProps {
  evalBefore?: number;
  evalAfter?: number;
  evaluation?: number;
  classification?: string;
}

export default function EvalBar({
  evalBefore,
  evalAfter,
  evaluation,
  classification,
}: EvalBarProps): React.JSX.Element {
  const currentEval = evalAfter !== undefined ? evalAfter : (evaluation ?? 0);
  const [displayEval, setDisplayEval] = useState<number>(evalBefore !== undefined ? evalBefore : currentEval);
  const [isBlunderFlash, setIsBlunderFlash] = useState<boolean>(false);

  useEffect(() => {
    setDisplayEval(currentEval);
    if (classification === "BLUNDER") {
      setIsBlunderFlash(true);
      const timer = setTimeout(() => setIsBlunderFlash(false), 800);
      return () => clearTimeout(timer);
    }
  }, [currentEval, classification]);

  // Clamp eval between -5.0 and +5.0 pawns
  const clampedEval = Math.max(-5.0, Math.min(5.0, displayEval));
  // Map -5.0..+5.0 to 0%..100% white height
  const whitePercentage = 50 + (clampedEval / 5.0) * 50;

  const formattedEval =
    displayEval > 0 ? `+${displayEval.toFixed(1)}` : displayEval.toFixed(1);

  return (
    <div
      className={`w-7 h-[520px] bg-slate-950 rounded-lg overflow-hidden flex flex-col justify-between border relative transition-all duration-300 shadow-xl ${
        isBlunderFlash
          ? "border-red-500 ring-2 ring-red-500/50"
          : "border-slate-800"
      }`}
    >
      {/* Top Black Side Score Label (if black leads) */}
      <div className="w-full text-center pt-1.5 z-10">
        {displayEval < 0 && (
          <span className="text-[10px] font-mono font-extrabold text-slate-300 bg-slate-900/90 px-1 py-0.5 rounded">
            {formattedEval}
          </span>
        )}
      </div>

      {/* Black top container (flex-1) */}
      <div className="w-full h-full flex flex-col justify-end">
        {/* White portion from bottom */}
        <div
          className="w-full bg-slate-100 transition-all duration-500 ease-out shadow-inner"
          style={{ height: `${whitePercentage}%` }}
        />
      </div>

      {/* Bottom White Side Score Label (if white leads or equal) */}
      <div className="w-full text-center pb-1.5 z-10">
        {displayEval >= 0 && (
          <span className="text-[10px] font-mono font-extrabold text-slate-900 bg-slate-200/90 px-1 py-0.5 rounded">
            {formattedEval}
          </span>
        )}
      </div>
    </div>
  );
}
