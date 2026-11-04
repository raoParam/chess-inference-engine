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

export function formatPawns(v: number): string {
  const a = Math.abs(v);
  const neg = v < 0;
  if (a >= MATE_EVAL_MAX - 100) {
    const diff = Math.round(MATE_EVAL_MAX - a);
    const n = diff > 0 ? Math.min(99, diff) : "";
    return `${neg ? "-" : ""}M${n}`;
  }
  if (a >= 10) return `${neg ? "-" : "+"}${Math.min(99, Math.round(a))}`;
  const s = a.toFixed(1);
  if (s === "0.0") return "0.0";
  return `${neg ? "-" : "+"}${s}`;
}

export function formatEval(l: Pick<EngineLine, "cp" | "mate">): string {
  if (l.mate !== null && l.mate !== 0) return `${l.mate < 0 ? "-" : ""}M${Math.min(99, Math.abs(l.mate))}`;
  return formatPawns((l.cp ?? 0) / 100);
}
