import { Chess } from "chess.js";
import { EngineEval, StockfishEngine } from "./stockfishEngine";

export interface PositionEval extends EngineEval {
  stage: 1 | 2;
}

export interface ScanPreset {
  fastMs: number;
  deepMs: number;
  fastMultipv: number;
  deepMultipv: number;
  maxCritical: number;
  minLossCp: number;
}

export const FAST_PRESET: ScanPreset = { fastMs: 250, deepMs: 800, fastMultipv: 2, deepMultipv: 3, maxCritical: 6, minLossCp: 80 };
export const DEEP_PRESET: ScanPreset = { fastMs: 400, deepMs: 2500, fastMultipv: 2, deepMultipv: 3, maxCritical: 10, minLossCp: 60 };

export function evalToCp(e: { cp: number | null; mate: number | null }): number {
  if (e.mate !== null && e.mate !== 0) return Math.sign(e.mate) * (10000 - Math.abs(e.mate));
  return e.cp ?? 0;
}

function terminalEval(fen: string): EngineEval | null {
  const chess = new Chess(fen);
  if (!chess.isGameOver()) return null;
  let cp = 0;
  if (chess.isCheckmate()) cp = chess.turn() === "w" ? -10000 : 10000;
  return { fen, bestMove: "", depth: 0, cp, mate: null, pv: [], lines: [], nps: 0, ms: 0 };
}

export interface ParsedGame {
  fens: string[]; // fens[i] = position before move i; last entry = final position
  sans: string[];
  ucis: string[];
}

export function parsePgn(pgn: string): ParsedGame {
  const game = new Chess();
  game.loadPgn(pgn);
  const history = game.history({ verbose: true });
  const start = game.getHeaders().FEN;
  const replay = new Chess(start || undefined);
  const fens = [replay.fen()];
  const sans: string[] = [];
  const ucis: string[] = [];
  for (const m of history) {
    replay.move(m.san);
    fens.push(replay.fen());
    sans.push(m.san);
    ucis.push(m.from + m.to + (m.promotion ?? ""));
  }
  return { fens, sans, ucis };
}

export interface ScanProgress {
  phase: 1 | 2;
  done: number;
  total: number;
}

export async function scanGame(
  engine: StockfishEngine,
  fens: string[],
  preset: ScanPreset,
  onProgress: (p: ScanProgress, evals: (PositionEval | null)[]) => void,
  cancel?: { cancelled: boolean },
  onPass1Done?: (evals: PositionEval[]) => void
): Promise<PositionEval[]> {
  const evals: (PositionEval | null)[] = new Array(fens.length).fill(null);

  // Pass 1: fast scan of every position
  for (let i = 0; i < fens.length; i++) {
    if (cancel?.cancelled) throw new Error("cancelled");
    const t = terminalEval(fens[i]);
    const e = t ?? (await engine.analyze(fens[i], { movetimeMs: preset.fastMs, multipv: preset.fastMultipv }));
    evals[i] = { ...e, stage: 1 };
    onProgress({ phase: 1, done: i + 1, total: fens.length }, evals);
  }

  onPass1Done?.(evals.slice() as PositionEval[]);

  // Find critical moves: biggest loss for the side that moved
  const losses: { i: number; loss: number }[] = [];
  for (let i = 0; i < fens.length - 1; i++) {
    const moverWhite = fens[i].split(" ")[1] !== "b";
    const delta = evalToCp(evals[i + 1]!) - evalToCp(evals[i]!);
    losses.push({ i, loss: moverWhite ? -delta : delta });
  }
  const critical = losses
    .filter((l) => l.loss >= preset.minLossCp)
    .sort((a, b) => b.loss - a.loss)
    .slice(0, preset.maxCritical);

  const need = new Set<number>();
  critical.forEach((c) => {
    need.add(c.i);
    need.add(c.i + 1);
  });
  const todo = [...need].sort((a, b) => a - b).filter((idx) => !terminalEval(fens[idx]));

  // Pass 2: deeper re-analysis of critical positions only
  let done = 0;
  for (const idx of todo) {
    if (cancel?.cancelled) throw new Error("cancelled");
    const e = await engine.analyze(fens[idx], { movetimeMs: preset.deepMs, multipv: preset.deepMultipv });
    evals[idx] = { ...e, stage: 2 };
    done++;
    onProgress({ phase: 2, done, total: todo.length }, evals);
  }
  return evals as PositionEval[];
}
