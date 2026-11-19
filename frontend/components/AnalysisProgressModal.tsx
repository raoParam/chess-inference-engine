"use client";

import React, { useEffect, useState } from "react";

const CHESS_TIPS = [
  "Control the center with your pawns and pieces.",
  "Develop your minor pieces before launching an attack.",
  "Look for undefended pieces before making a move.",
  "Always check your opponent's threats.",
  "Improve your king safety before opening the position.",
];

interface AnalysisProgressModalProps {
  status: string;
  progress?: number;
}

export default function AnalysisProgressModal({
  status,
  progress,
}: AnalysisProgressModalProps): React.JSX.Element {
  const [tipIndex, setTipIndex] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setTipIndex((current) => (current + 1) % CHESS_TIPS.length);
    }, 7000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/60 p-4 [padding-top:calc(1rem+env(safe-area-inset-top))] [padding-bottom:calc(1rem+env(safe-area-inset-bottom))]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="analysis-progress-title"
    >
      <div className="w-full max-w-sm max-h-[calc(100dvh-2rem-env(safe-area-inset-top)-env(safe-area-inset-bottom))] overflow-y-auto rounded-2xl border border-[#363430] bg-[#262522] p-5 shadow-2xl [padding-bottom:calc(1.25rem+env(safe-area-inset-bottom))]">
        <div className="flex items-center gap-3">
          <img src="/icon.png" alt="" className="h-9 w-9 rounded-xl object-contain" />
          <div className="min-w-0">
            <h2 id="analysis-progress-title" className="text-base font-bold text-white">
              Analyzing your game
            </h2>
            <p className="mt-1 text-xs text-[#a8a6a2]">{status}</p>
          </div>
        </div>

        <div className="mt-5 flex items-center justify-between text-xs">
          <span className="font-semibold text-[#c3c0b9]">Analysis progress</span>
          <span className="font-bold text-[#81b64c]">{typeof progress === "number" ? `${progress}%` : "Working"}</span>
        </div>
        <div
          className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-[#1b1a17]"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={typeof progress === "number" ? progress : undefined}
          aria-label="Game analysis progress"
        >
          <div
            className="h-full rounded-full bg-[#81b64c] transition-[width] duration-300 ease-out"
            style={{ width: typeof progress === "number" ? `${progress}%` : "35%" }}
          />
        </div>

        <div className="mt-5 rounded-xl border border-[#363430] bg-[#1b1a17] p-3">
          <p className="text-[10px] font-bold uppercase tracking-wider text-[#81b64c]">Chess tip</p>
          <p className="mt-1 text-xs leading-relaxed text-[#c3c0b9]">{CHESS_TIPS[tipIndex]}</p>
        </div>
      </div>
    </div>
  );
}
