"use client";

import React, { useEffect, useRef } from "react";
import { MoveAnalysis } from "../lib/api";
import { getBadgeColor } from "./MoveList";

interface MoveStripProps {
  moves: MoveAnalysis[];
  selectedMoveIndex: number;
  onSelectMove: (index: number) => void;
}

export default function MoveStrip({ moves, selectedMoveIndex, onSelectMove }: MoveStripProps): React.JSX.Element {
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
    <div
      ref={boxRef}
      className="relative flex items-center gap-1 overflow-x-auto bg-[#262522] border border-[#363430] rounded-xl px-2 py-1.5 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
    >
      {moves.map((m, i) => {
        const badge = getBadgeColor(m.classification);
        return (
          <React.Fragment key={i}>
            {i % 2 === 0 && <span className="shrink-0 pl-1 text-[11px] text-[#797774]">{i / 2 + 1}.</span>}
            <button
              ref={(el) => {
                itemRefs.current[i] = el;
              }}
              onClick={() => onSelectMove(i)}
              className={`shrink-0 flex items-center gap-1 rounded-md px-2 py-1 font-mono text-sm ${
                i === selectedMoveIndex ? "bg-[#3d3a36] text-white" : "text-[#c3c1be]"
              }`}
            >
              {m.move_san}
              <span className={`rounded px-1 text-[9px] ${badge.bg}`}>{badge.label}</span>
            </button>
          </React.Fragment>
        );
      })}
    </div>
  );
}
