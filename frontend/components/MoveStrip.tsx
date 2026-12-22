"use client";

import React, { useEffect, useRef } from "react";
import { MoveAnalysis } from "../lib/api";
import { CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";

interface MoveStripProps {
  moves: MoveAnalysis[];
  selectedMoveIndex: number;
  onSelectMove: (index: number) => void;
  onPrev?: () => void;
  onNext?: () => void;
  canPrev?: boolean;
  canNext?: boolean;
}

export default function MoveStrip({
  moves,
  selectedMoveIndex,
  onSelectMove,
  onPrev,
  onNext,
  canPrev,
  canNext,
}: MoveStripProps): React.JSX.Element {
  const boxRef = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([]);

  useEffect(() => {
    const box = boxRef.current;
    const el = itemRefs.current[selectedMoveIndex];
    if (box && el) {
      const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      box.scrollTo({ left: el.offsetLeft - box.clientWidth / 2 + el.clientWidth / 2, behavior: reduced ? "auto" : "smooth" });
    }
  }, [selectedMoveIndex]);

  return (
    <div className="h-full bg-[#262522] border border-[#363430] rounded-xl px-1.5 py-1 flex items-center gap-1">
      <button
        type="button"
        onClick={onPrev}
        disabled={!canPrev}
        aria-label="Previous move"
        className="w-10 h-10 sm:w-8 sm:h-8 flex items-center justify-center shrink-0 rounded-lg bg-[#1b1a17] hover:bg-[#2f2d28] active:scale-95 border border-[#363430] text-white text-lg leading-none disabled:opacity-30 transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
      >
        ‹
      </button>
      <div
        ref={boxRef}
        className="flex-1 min-w-0 relative flex items-center gap-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden [mask-image:linear-gradient(to_right,transparent,black_12px,black_calc(100%-12px),transparent)] px-2"
      >
        {moves.map((m, i) => {
          const badge = CLASSIFICATION_CONFIG[m.classification?.toUpperCase()];
          return (
            <React.Fragment key={`${m.move_san || m.move_uci || i}-${i}`}>
              {i % 2 === 0 && <span className="shrink-0 pl-1 text-[11px] text-[#a8a6a2] tabular-nums">{i / 2 + 1}.</span>}
              <button
                type="button"
                ref={(el) => {
                  itemRefs.current[i] = el;
                }}
                aria-current={i === selectedMoveIndex ? "step" : undefined}
                onClick={() => onSelectMove(i)}
                className={`shrink-0 min-h-[36px] flex items-center gap-1 rounded-md px-2 py-1 font-mono text-sm transition-all duration-150 active:scale-95 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                  i === selectedMoveIndex ? "bg-[#3d3a36] text-white shadow-sm ring-1 ring-[#81b64c]/40 font-bold" : "text-[#c3c1be] hover:bg-[#262522] hover:text-white"
                }`}
              >
                {m.move_san || m.move_uci || ""}
                {m.classificationStatus === "pending" || m.classificationStatus === "analyzing" ? (
                  <span role="status" className="size-3 shrink-0 rounded-full border border-[#81b64c] border-t-transparent animate-spin" aria-label="Analyzing" />
                ) : badge && <span title={badge.text} aria-label={badge.text} className={`size-5 shrink-0 rounded-full flex items-center justify-center text-xs leading-none ${badge.bg}`}>{badge.icon}</span>}
              </button>
            </React.Fragment>
          );
        })}
      </div>
      <button
        type="button"
        onClick={onNext}
        disabled={!canNext}
        aria-label="Next move"
        className="w-10 h-10 sm:w-8 sm:h-8 flex items-center justify-center shrink-0 rounded-lg bg-[#1b1a17] hover:bg-[#2f2d28] active:scale-95 border border-[#363430] text-white text-lg leading-none disabled:opacity-30 transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
      >
        ›
      </button>
    </div>
  );
}
