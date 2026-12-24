"use client";

import React, { useEffect, useState } from "react";

interface ChessTip {
  category: "Static Concept" | "Dynamic Concept" | "Chess Term";
  text: string;
}

const CHESS_TIPS: ChessTip[] = [
  // Static concepts
  { category: "Static Concept", text: "Develop your minor pieces (knights and bishops) toward the center before launching an attack." },
  { category: "Static Concept", text: "Move each piece to its optimal square — avoid moving the same piece twice in the opening without a clear threat." },
  { category: "Static Concept", text: "Control the central squares (e4, d4, e5, d5) with pawns and pieces to maximize mobility." },
  { category: "Static Concept", text: "Castle early to tuck your king to safety and connect your rooks on the back rank." },
  { category: "Static Concept", text: "Place your rooks on open or half-open files where they exert maximum pressure." },
  { category: "Static Concept", text: "A rook on the 7th rank cuts off the enemy king and attacks unmoved pawns from behind." },
  { category: "Static Concept", text: "Keep the bishop pair in open positions — two bishops working together dominate knights across long diagonals." },
  { category: "Static Concept", text: "Avoid pushing pawns in front of your castled king unnecessarily; every pawn move leaves permanent weak squares behind." },

  // Dynamic concepts
  { category: "Dynamic Concept", text: "Always look for undefended pieces and check your opponent's most forcing threats before committing to a move." },
  { category: "Dynamic Concept", text: "Calculate forcing moves first: Checks, Captures, and Threats (CCT)." },
  { category: "Dynamic Concept", text: "Understand weaknesses: target squares, pawns, or pieces that can only be defended awkwardly." },
  { category: "Dynamic Concept", text: "Target backward pawns on half-open files — fix them with a blockade so they cannot advance safely." },
  { category: "Dynamic Concept", text: "Develop with tempo: whenever possible, improve a piece while creating a direct threat." },
  { category: "Dynamic Concept", text: "Trade off your opponent's best defender before starting a kingside attack." },
  { category: "Dynamic Concept", text: "Activate your king in the endgame — once queens are off, the king becomes a powerful fighting piece." },

  // Essential chess vocabulary / terms
  { category: "Chess Term", text: "Zwischenzug (in-between move): inserting a forcing check or threat before playing an expected recapture." },
  { category: "Chess Term", text: "Zugzwang: a position where any legal move you make worsens your situation — deadly in pawn and rook endgames." },
  { category: "Chess Term", text: "Desperado sacrifice: a doomed piece that captures as much material as possible (or forces stalemate) before being taken." },
  { category: "Chess Term", text: "Outpost: a protected square on the 4th–6th rank where your knight or bishop cannot be attacked by enemy pawns." },
  { category: "Chess Term", text: "Isolated Queen's Pawn (IQP): a lone d-pawn with no neighboring c- or e-pawns — grants active piece play, but the square in front is a weakness." },
  { category: "Chess Term", text: "Stonewall Structure: a solid pawn chain (d4–e3–f4) that clamps e5 for a kingside attack, though the e4 square can become weak." },
  { category: "Chess Term", text: "Backward Pawn: a pawn left behind its neighbors that cannot advance safely, making it a chronic target on a half-open file." },
  { category: "Chess Term", text: "Passed Pawn: a pawn with no enemy pawns ahead on its own or adjacent files — push it or use it to tie down enemy pieces." },
  { category: "Chess Term", text: "Prophylaxis: anticipating your opponent's plan and neutralizing it before it even begins." },
  { category: "Chess Term", text: "Skewer: attacking a valuable piece so that when it moves, a less valuable piece behind it is won." },
  { category: "Chess Term", text: "Deflection: forcing or luring a key defending piece away from the square or piece it protects." },
  { category: "Chess Term", text: "Battery: aligning two long-range pieces (e.g. queen + bishop or queen + rook) on the same diagonal, file, or rank." },
  { category: "Chess Term", text: "Exchange Sacrifice: giving up a rook for a minor piece to win a dominant outpost, safer king, or lasting attack." },
  { category: "Chess Term", text: "Fianchetto: developing a bishop to b2/g2 (or b7/g7) to slice across the long central diagonal." },
  { category: "Chess Term", text: "Opposition: placing kings directly facing each other with one square between — the key to winning pawn endgames." },
];

interface AnalysisProgressModalProps {
  status: string;
  progress?: number;
}

function createShuffledIndices(length: number): number[] {
  const arr = Array.from({ length }, (_, i) => i);
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
  return arr;
}

export default function AnalysisProgressModal({
  status,
  progress,
}: AnalysisProgressModalProps): React.JSX.Element {
  // SSR-stable deterministic initial deck to avoid React hydration mismatches.
  const [deck, setDeck] = useState<{ order: number[]; pos: number }>(() => ({
    order: Array.from({ length: CHESS_TIPS.length }, (_, i) => i),
    pos: 0,
  }));

  useEffect(() => {
    // Shuffle only after client mount so SSR and initial client render match identically.
    setDeck({ order: createShuffledIndices(CHESS_TIPS.length), pos: 0 });
    const timer = window.setInterval(() => {
      setDeck((curr) => {
        const nextPos = curr.pos + 1;
        if (nextPos < curr.order.length) {
          return { order: curr.order, pos: nextPos };
        }
        // Start a fresh shuffled cycle without repeating the last shown tip immediately
        const fresh = createShuffledIndices(CHESS_TIPS.length);
        const lastShown = curr.order[curr.order.length - 1];
        if (fresh.length > 1 && fresh[0] === lastShown) {
          [fresh[0], fresh[1]] = [fresh[1], fresh[0]];
        }
        return { order: fresh, pos: 0 };
      });
    }, 6500);
    return () => window.clearInterval(timer);
  }, []);

  const tip = CHESS_TIPS[deck.order[deck.pos]];
  const clampedProgress =
    typeof progress === "number" ? Math.max(0, Math.min(100, Math.round(progress))) : undefined;

  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-black/60 p-4 [padding-top:calc(1rem+env(safe-area-inset-top))] [padding-bottom:calc(1rem+env(safe-area-inset-bottom))]"
      role="dialog"
      aria-modal="true"
      aria-labelledby="analysis-progress-title"
      aria-describedby="analysis-progress-status"
    >
      <div className="w-full max-w-sm max-h-[calc(100dvh-2rem-env(safe-area-inset-top)-env(safe-area-inset-bottom))] overflow-y-auto rounded-2xl border border-[#363430] bg-[#262522] p-5 shadow-2xl">
        <div className="flex items-center gap-3">
          <img src="/icon.png" alt="" width={36} height={36} className="h-9 w-9 shrink-0 rounded-xl object-contain" />
          <div className="min-w-0">
            <h2 id="analysis-progress-title" className="text-base font-bold text-white">
              Analyzing your game
            </h2>
            <p id="analysis-progress-status" className="mt-1 text-xs text-[#a8a6a2] break-words" aria-live="polite">{status}</p>
          </div>
        </div>

        <div className="mt-5 flex items-center justify-between text-xs">
          <span className="font-semibold text-[#c3c0b9]">Analysis progress</span>
          <span className="font-bold text-[#81b64c]">{clampedProgress !== undefined ? `${clampedProgress}%` : "Working"}</span>
        </div>
        <div
          className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-[#1b1a17]"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={clampedProgress}
          aria-label="Game analysis progress"
        >
          <div
            className={`h-full rounded-full bg-[#81b64c] transition-[width] duration-300 ease-out ${clampedProgress === undefined ? "motion-safe:animate-pulse" : ""}`}
            style={{ width: clampedProgress !== undefined ? `${clampedProgress}%` : "35%" }}
          />
        </div>

        <div className="mt-5 rounded-xl border border-[#363430] bg-[#1b1a17] p-3">
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#81b64c]">{tip.category}</p>
          <p className="mt-1 min-h-[3.5rem] text-xs leading-relaxed text-[#c3c0b9]">{tip.text}</p>
        </div>
      </div>
    </div>
  );
}
