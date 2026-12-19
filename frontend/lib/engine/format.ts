import { Chess } from "chess.js";
import type { EngineLine } from "./stockfishEngine";

const FIG: Record<string, string> = { N: "♘", B: "♗", R: "♖", Q: "♕", K: "♔" };

export function toFigurine(san: string): string {
  return san.replace(/(^|\s)([NBRQK])(?=[a-h1-8x])/g, (_m, sp: string, p: string) => sp + FIG[p]);
}

export function uciLineToSan(fen: string, pv: string[], maxPlies = 10): string {
  let chess: Chess;
  try {
    chess = new Chess(fen);
  } catch {
    return "";
  }
  const parts: string[] = [];
  let first = true;
  for (const u of pv.slice(0, maxPlies)) {
    const turn = chess.turn();
    const n = typeof chess.moveNumber === "function" ? chess.moveNumber() : parseInt(chess.fen().split(" ")[5] || "1", 10);
    let mv;
    try {
      mv = chess.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u.length > 4 ? u[4] : undefined });
    } catch {
      break;
    }
    if (!mv) break;
    if (turn === "w") parts.push(`${n}. ${mv.san}`);
    else parts.push(first ? `${n}... ${mv.san}` : mv.san);
    first = false;
  }
  return toFigurine(parts.join(" "));
}

export const MATE_EVAL_MAX = 999;

export function evaluationPercentage(pawns: number, label: string, checkmated = false): number {
  if (label.startsWith("M") || (checkmated && label === "1-0")) return 100;
  if (label.startsWith("-M") || (checkmated && label === "0-1")) return 0;
  if (label === "1/2-1/2") return 50;
  if (label === "1-0") return 98.5;
  if (label === "0-1") return 1.5;
  // Saturate smoothly while retaining a visible margin for finite evaluations.
  return 50 + 48.5 * Math.tanh((Number.isFinite(pawns) ? pawns : 0) / 3.5);
}

export function getMateDistanceFromContinuation(fen?: string, continuation?: string[]): number | null {
  if (!fen || !continuation || continuation.length === 0) return null;
  try {
    const c = new Chess(fen);
    for (let i = 0; i < continuation.length; i++) {
      const u = continuation[i].trim();
      if (!u) break;
      let mv;
      try {
        mv = c.move({ from: u.slice(0, 2), to: u.slice(2, 4), promotion: u.length > 4 ? u[4] : undefined });
      } catch {
        try {
          mv = c.move(u);
        } catch {
          break;
        }
      }
      if (!mv) break;
      if (c.isCheckmate()) {
        const plies = i + 1;
        return Math.max(1, Math.ceil(plies / 2));
      }
    }
  } catch {}
  return null;
}

export function formatPawns(
  v: number,
  fen?: string,
  gameResult?: string,
  liveMate?: number | null,
  continuation?: string[]
): string {
  // 1. Explicit game termination result (1-0, 0-1, 1/2-1/2)
  if (gameResult) {
    const norm = gameResult.trim();
    if (norm === "1-0" || norm === "0-1") return norm;
    if (norm === "1/2-1/2" || norm === "½-½" || norm.includes("1/2")) return "1/2-1/2";
  }

  // 2. FEN evaluation for terminal positions (checkmate, draw by stalemate, insufficient material)
  if (fen) {
    try {
      const c = new Chess(fen);
      if (c.isCheckmate()) {
        return c.turn() === "w" ? "0-1" : "1-0";
      }
      if (c.isDraw() || c.isStalemate() || c.isInsufficientMaterial()) {
        return "1/2-1/2";
      }
    } catch {
      // Invalid FEN, ignore
    }
  }

  // 3. If live engine found a forced mate on the current position, use its exact mate distance
  if (liveMate !== null && liveMate !== undefined && liveMate !== 0) {
    const dist = Math.min(99, Math.abs(liveMate));
    return `${liveMate < 0 ? "-" : ""}M${dist}`;
  }

  const a = Math.abs(v);
  const neg = v < 0;

  // 4. Forced mate detection (|v| >= MATE_EVAL_MAX - 100)
  if (a >= MATE_EVAL_MAX - 100) {
    const diff = Math.round(MATE_EVAL_MAX - a);
    if (diff > 0) {
      return `${neg ? "-" : ""}M${Math.min(99, diff)}`;
    }

    // diff <= 0 (e.g. flat 999.0 or -999.0)
    // Try to extract exact mate distance from continuation moves
    const contMate = getMateDistanceFromContinuation(fen, continuation);
    if (contMate !== null) {
      return `${neg ? "-" : ""}M${contMate}`;
    }

    // Check if any legal move immediately delivers checkmate (true M1)
    if (fen) {
      try {
        const c = new Chess(fen);
        const legal = c.moves({ verbose: true });
        if (legal.some((m) => m.san.includes("#"))) {
          return `${neg ? "-" : ""}M1`;
        }
      } catch {}
    }

    // If continuation exists but didn't reach checkmate, estimate from ply length
    if (continuation && continuation.length > 0) {
      const est = Math.max(1, Math.ceil(continuation.length / 2));
      return `${neg ? "-" : ""}M${est}`;
    }

    return `${neg ? "-" : ""}M`;
  }

  // 5. Standard pawns evaluation
  if (a >= 10) return `${neg ? "-" : "+"}${Math.min(99, Math.round(a))}`;
  const s = a.toFixed(1);
  if (s === "0.0") return "0.0";
  return `${neg ? "-" : "+"}${s}`;
}

export function formatEval(l: Pick<EngineLine, "cp" | "mate">): string {
  if (l.mate !== null) {
    if (l.mate === 0) return "M1";
    return `${l.mate < 0 ? "-" : ""}M${Math.min(99, Math.abs(l.mate))}`;
  }
  return formatPawns((l.cp ?? 0) / 100);
}
