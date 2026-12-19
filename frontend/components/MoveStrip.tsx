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
      box.scrollTo({ left: el.offsetLeft - box.clientWidth / 2 + el.clientWidth / 2, behavior: "smooth" });
    }
  }, [selectedMoveIndex]);

  return (
    <div className="h-full bg-[#262522] border border-[#363430] rounded-xl px-1.5 flex items-center gap-1">
      <button
        onClick={onPrev}
        disabled={!canPrev}
        aria-label="Previous move"
        className="w-8 h-8 shrink-0 rounded-lg bg-[#1b1a17] hover:bg-[#262522] active:scale-95 border border-[#363430] text-white disabled:opacity-30 transition-all duration-150"
      >
        ‹
      </button>
      <div
        ref={boxRef}
        className="flex-1 min-w-0 relative flex items-center gap-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {moves.map((m, i) => {
          const badge = CLASSIFICATION_CONFIG[m.classification?.toUpperCase()];
          return (
            <React.Fragment key={`${m.move_san || m.move_uci || i}-${i}`}>
              {i % 2 === 0 && <span className="shrink-0 pl-1 text-[11px] text-[#797774]">{i / 2 + 1}.</span>}
              <button
                ref={(el) => {
                  itemRefs.current[i] = el;
                }}
                onClick={() => onSelectMove(i)}
                className={`shrink-0 flex items-center gap-1 rounded-md px-2 py-1 font-mono text-sm transition-all duration-150 active:scale-95 ${
                  i === selectedMoveIndex ? "bg-[#3d3a36] text-white shadow-sm ring-1 ring-[#81b64c]/40 font-bold" : "text-[#c3c1be] hover:bg-[#262522] hover:text-white"
                }`}
              >
                {m.move_san || m.move_uci || ""}
                {m.classificationStatus === "pending" || m.classificationStatus === "analyzing" ? (
                  <span className="size-3 rounded-full border border-[#81b64c] border-t-transparent animate-spin" aria-label="Analyzing" />
                ) : badge && <span title={badge.text} className={`size-5 rounded-full flex items-center justify-center text-xs ${badge.bg}`}>{badge.icon}</span>}
              </button>
            </React.Fragment>
          );
        })}
      </div>
      <button
        onClick={onNext}
        disabled={!canNext}
        aria-label="Next move"
        className="w-8 h-8 shrink-0 rounded-lg bg-[#1b1a17] hover:bg-[#262522] active:scale-95 border border-[#363430] text-white disabled:opacity-30 transition-all duration-150"
      >
        ›
      </button>
    </div>
  );
}
