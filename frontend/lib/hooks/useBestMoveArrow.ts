import { useMemo } from "react";
import { Chess } from "chess.js";
import { MoveAnalysis } from "../api";

export function useBestMoveArrow(
  liveFen: string,
  liveLines: Array<{ pv?: string[] }>,
  exploreMode: boolean,
  moves: MoveAnalysis[],
  selectedMoveIndex: number,
  currentAnalysis: MoveAnalysis | null
): { from: string; to: string } | null {
  return useMemo(() => {
    let bestArrow: { from: string; to: string } | null = null;

    try {
      const bCurrent = new Chess(liveFen);
      if (bCurrent.isGameOver()) return null;

      const turn = bCurrent.turn();

      // Green Arrow: Best move for current side to move
      if (liveLines && liveLines.length > 0 && liveLines[0]?.pv && liveLines[0].pv.length > 0) {
        const uci = liveLines[0].pv[0];
        if (uci && uci.length >= 4) {
          try {
            const testGame = new Chess(liveFen);
            const m = testGame.move({
              from: uci.slice(0, 2),
              to: uci.slice(2, 4),
              promotion: uci.length > 4 ? (uci[4] as any) : undefined,
            });
            if (m && m.color === turn) {
              bestArrow = { from: m.from, to: m.to };
            }
          } catch {}
        }
      }

      if (!bestArrow && !exploreMode && moves[selectedMoveIndex + 1]?.best_move) {
        try {
          const testGame = new Chess(liveFen);
          const m = testGame.move(moves[selectedMoveIndex + 1].best_move);
          if (m && m.color === turn) {
            bestArrow = { from: m.from, to: m.to };
          }
        } catch {
          const raw = moves[selectedMoveIndex + 1].best_move;
          if (raw && raw.length >= 4) {
            try {
              const testGame = new Chess(liveFen);
              const m = testGame.move({ from: raw.slice(0, 2), to: raw.slice(2, 4) });
              if (m && m.color === turn) bestArrow = { from: m.from, to: m.to };
            } catch {}
          }
        }
      }

      if (!bestArrow && currentAnalysis?.continuation) {
        for (const cand of currentAnalysis.continuation) {
          try {
            const testGame = new Chess(liveFen);
            const m = testGame.move(cand);
            if (m && m.color === turn) {
              bestArrow = { from: m.from, to: m.to };
              break;
            }
          } catch {}
        }
      }
    } catch {}

    return bestArrow;
  }, [liveFen, liveLines, exploreMode, moves, selectedMoveIndex, currentAnalysis]);
}
