import { Chess } from "chess.js";
import { EngineEval, StockfishEngine } from "./stockfishEngine";
import type {
  AnalysisEvidence,
  MoveEvidence,
  PositionEvalEvidence,
  EngineCandidateLine,
} from "@/lib/types/evidence";

export interface PositionEval extends EngineEval {
  stage: 1 | 2;
  playedLine?: EngineCandidateLine;
}

export interface ScanPreset {
  fastMs: number;
  deepMs: number;
  fastMultipv: number;
  deepMultipv: number;
  maxCritical: number;
  minLossCp: number;
}

export const FAST_PRESET: ScanPreset = { fastMs: 500, deepMs: 2000, fastMultipv: 3, deepMultipv: 3, maxCritical: 14, minLossCp: 45 };
export const DEEP_PRESET: ScanPreset = { fastMs: 400, deepMs: 2500, fastMultipv: 2, deepMultipv: 3, maxCritical: 10, minLossCp: 60 };

export function evalToCp(e: { cp: number | null; mate: number | null }): number {
  if (e.mate !== null && e.mate !== 0) return Math.sign(e.mate) * (10000 - Math.abs(e.mate));
  return e.cp ?? 0;
}

export function terminalEval(fen: string): EngineEval | null {
  const chess = new Chess(fen);
  if (!chess.isGameOver()) return null;
  let cp = 0;
  if (chess.isCheckmate()) cp = chess.turn() === "w" ? -10000 : 10000;
  return { fen, bestMove: "", depth: 0, cp, mate: null, pv: [], lines: [], nps: 0, ms: 0 };
}

export async function analyzePosition(engine: StockfishEngine, fen: string, options: Parameters<StockfishEngine["analyze"]>[1]): Promise<EngineEval> {
  const terminal = terminalEval(fen);
  if (terminal) return terminal;
  const evaluation = await engine.analyze(fen, options);
  if (!evaluation.bestMove || evaluation.depth === 0 || (evaluation.cp === null && evaluation.mate === null)) {
    throw new Error("Stockfish did not finish evaluating the position.");
  }
  return evaluation;
}

/** Evaluate the actual move at its original root when MultiPV omitted it. */
export async function analyzePlayedPosition(
  engine: StockfishEngine,
  fen: string,
  playedUci: string | undefined,
  stage: 1 | 2,
  options: Parameters<StockfishEngine["analyze"]>[1],
): Promise<PositionEval> {
  const root = await analyzePosition(engine, fen, options);
  const result: PositionEval = { ...root, stage };
  if (!playedUci || root.bestMove === playedUci || root.lines.some(line =>
    line.pv[0] === playedUci && line.depth >= root.depth - 1
  ) || terminalEval(fen)) return result;

  const played = await analyzePosition(engine, fen, {
    movetimeMs: options.movetimeMs,
    multipv: 1,
    searchMove: playedUci,
    isStale: options.isStale,
  });
  if (played.bestMove === playedUci && played.depth >= root.depth - 1) {
    result.playedLine = {
      multipv: 1, depth: played.depth, best_move_uci: playedUci,
      score_cp: played.cp, mate_in: played.mate, pv: played.pv.slice(0, 20),
    };
  }
  return result;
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
  playedMoves?: string[]
): Promise<PositionEval[]> {
  const evals: (PositionEval | null)[] = new Array(fens.length).fill(null);

  // Pass 1: fast scan of every position
  for (let i = 0; i < fens.length; i++) {
    if (cancel?.cancelled) throw new Error("cancelled");
    evals[i] = await analyzePlayedPosition(engine, fens[i], playedMoves?.[i], 1, { movetimeMs: preset.fastMs, multipv: preset.fastMultipv, isStale: () => !!cancel?.cancelled });
    onProgress({ phase: 1, done: i + 1, total: fens.length }, evals);
  }

  // Find critical moves: biggest loss for the side that moved
  const losses: { i: number; loss: number; expectedLoss: number }[] = [];
  for (let i = 0; i < fens.length - 1; i++) {
    const moverWhite = fens[i].split(" ")[1] !== "b";
    const sign = moverWhite ? 1 : -1;
    const before = evalToCp(evals[i]!) * sign;
    const root = evals[i]!;
    const played = root.playedLine;
    const candidate = root.lines.find(line => line.pv[0] === playedMoves?.[i] && line.depth >= root.depth - 1);
    const after = played && played.best_move_uci === playedMoves?.[i]
      ? evalToCp({ cp: played.score_cp ?? null, mate: played.mate_in ?? null }) * sign
      : candidate ? evalToCp(candidate) * sign : evalToCp(evals[i + 1]!) * sign;
    const points = (cp: number) => 1 / (1 + Math.exp(-0.00368208 * cp));
    losses.push({ i, loss: before - after, expectedLoss: points(before) - points(after) });
  }
  const critical = losses
    .filter((l) => l.loss >= preset.minLossCp)
    .sort((a, b) => b.expectedLoss - a.expectedLoss)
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
    evals[idx] = await analyzePlayedPosition(engine, fens[idx], playedMoves?.[idx], 2, { movetimeMs: preset.deepMs, multipv: preset.deepMultipv, isStale: () => !!cancel?.cancelled });
    done++;
    onProgress({ phase: 2, done, total: todo.length }, evals);
  }
  return evals as PositionEval[];
}

export function toPositionEvalEvidence(e: PositionEval): PositionEvalEvidence {
  const alt_lines: EngineCandidateLine[] = (e.lines || []).slice(1).map((l) => ({
    multipv: l.multipv,
    depth: l.depth,
    score_cp: l.cp,
    mate_in: l.mate,
    best_move_uci: l.pv[0] || "",
    pv: l.pv.slice(0, 20),
  }));

  return {
    score_cp: e.cp,
    mate_in: e.mate,
    depth: e.depth,
    best_move_uci: e.bestMove || (e.pv[0] || ""),
    pv: (e.pv || []).slice(0, 20),
    alt_lines,
    played_line: e.playedLine,
  };
}

export function buildAnalysisEvidence(
  pgn: string,
  evals: PositionEval[],
  totalTimeMs: number = 0
): AnalysisEvidence {
  const parsed = parsePgn(pgn);
  const moves: MoveEvidence[] = [];

  const headers = new Chess();
  try {
    headers.loadPgn(pgn);
  } catch {}
  const meta = headers.getHeaders();

  for (let i = 0; i < parsed.sans.length; i++) {
    const fenBefore = parsed.fens[i];
    const fenAfter = parsed.fens[i + 1];
    const turn = fenBefore.split(" ")[1] === "b" ? "b" : "w";
    const rating = Number(turn === "w" ? meta.WhiteElo : meta.BlackElo);
    const evalBefore = evals[i]
      ? toPositionEvalEvidence(evals[i])
      : { depth: 0, best_move_uci: "", pv: [] };
    const evalAfter = evals[i + 1]
      ? toPositionEvalEvidence(evals[i + 1])
      : { depth: 0, best_move_uci: "", pv: [] };
    const stage = (evals[i]?.stage === 2 && evals[i + 1]?.stage === 2) ? 2 : 1;

    moves.push({
      index: i,
      turn,
      player_rating: Number.isInteger(rating) && rating >= 100 && rating <= 3500 ? rating : undefined,
      san: parsed.sans[i],
      uci: parsed.ucis[i],
      fen_before: fenBefore,
      fen_after: fenAfter,
      eval_before: evalBefore,
      eval_after: evalAfter,
      stage,
      time_spent_ms: (evals[i]?.ms || 0) + (evals[i + 1]?.ms || 0),
    });
  }

  return {
    schema_version: "1.0",
    client_engine: {
      name: "Stockfish 19 Lite",
      version: "19.0.0",
      build: "wasm-single-threaded",
      hash_mb: 16,
      total_time_ms: totalTimeMs,
    },
    game_metadata: {
      event: meta.Event || undefined,
      site: meta.Site || undefined,
      date: meta.Date || undefined,
      white: meta.White || undefined,
      black: meta.Black || undefined,
      result: meta.Result || undefined,
    },
    moves,
  };
}
