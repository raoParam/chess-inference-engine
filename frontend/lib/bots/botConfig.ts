import { Chess } from "chess.js";
import type { EngineLine, StockfishEngine } from "@/lib/engine/stockfishEngine";

export type BotTier = "Beginner" | "Intermediate" | "Early-Advanced" | "Advanced";

export interface BotProfile {
  id: "pippin" | "rooki" | "veyra" | "zerith";
  name: string;
  rating: number;
  tier: BotTier;
  tagline: string;
  accent: string;
  skillLevel: number;
  uciLimitStrength: boolean;
  uciElo?: number;
  depth: number;
  multipv: number;
  /** Probability [0..1] of picking a suboptimal candidate when multipv > 1. */
  blunderRate: number;
  timeUsage: number;
}

export const BOTS: BotProfile[] = [
  {
    id: "pippin",
    name: "Pippin",
    rating: 400,
    tier: "Beginner",
    tagline: "Curious apprentice who loves pushing pawns and sometimes forgets what's defended.",
    accent: "#81b64c",
    skillLevel: 0,
    uciLimitStrength: false,
    depth: 2,
    multipv: 5,
    blunderRate: 0.65,
    timeUsage: 0.9,
  },
  {
    id: "rooki",
    name: "Rooki",
    rating: 1000,
    tier: "Intermediate",
    tagline: "Tactical club player who spots basic forks, but can stumble under pressure.",
    accent: "#5c8bb0",
    skillLevel: 4,
    uciLimitStrength: false,
    depth: 5,
    multipv: 3,
    blunderRate: 0.35,
    timeUsage: 0.97,
  },
  {
    id: "veyra",
    name: "Veyra",
    rating: 1600,
    tier: "Early-Advanced",
    tagline: "Sharp positional strategist who punishes inaccuracies and seizes open files.",
    accent: "#d4b184",
    skillLevel: 13,
    uciLimitStrength: true,
    uciElo: 1600,
    depth: 10,
    multipv: 2,
    blunderRate: 0.12,
    timeUsage: 1.04,
  },
  {
    id: "zerith",
    name: "Zerith",
    rating: 2400,
    tier: "Advanced",
    tagline: "Relentless grandmaster-tier tactician. One slip and it's over.",
    accent: "#e07871",
    skillLevel: 20,
    uciLimitStrength: false,
    depth: 14,
    multipv: 1,
    blunderRate: 0,
    timeUsage: 1.1,
  },
];

export interface TimeFormat {
  id: string;
  label: string;
  category: "Untimed" | "Bullet" | "Blitz" | "Rapid";
  initialSeconds: number | null;
  incrementSeconds: number;
  pgnTimeControl: string;
}

export const TIME_FORMATS: TimeFormat[] = [
  { id: "untimed", label: "Untimed", category: "Untimed", initialSeconds: null, incrementSeconds: 0, pgnTimeControl: "-" },
  { id: "1+0", label: "1 min", category: "Bullet", initialSeconds: 60, incrementSeconds: 0, pgnTimeControl: "60" },
  { id: "3+0", label: "3 min", category: "Blitz", initialSeconds: 180, incrementSeconds: 0, pgnTimeControl: "180" },
  { id: "3+2", label: "3 | 2", category: "Blitz", initialSeconds: 180, incrementSeconds: 2, pgnTimeControl: "180+2" },
  { id: "5+0", label: "5 min", category: "Blitz", initialSeconds: 300, incrementSeconds: 0, pgnTimeControl: "300" },
  { id: "10+0", label: "10 min", category: "Rapid", initialSeconds: 600, incrementSeconds: 0, pgnTimeControl: "600" },
  { id: "15+10", label: "15 | 10", category: "Rapid", initialSeconds: 900, incrementSeconds: 10, pgnTimeControl: "900+10" },
];

export function formatClockSeconds(seconds: number | null): string | undefined {
  if (seconds === null) return undefined;
  const clamped = Math.max(0, Math.ceil(seconds));
  const mins = Math.floor(clamped / 60);
  const secs = clamped % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

export async function configureBotEngine(engine: StockfishEngine, bot: BotProfile): Promise<void> {
  const options: Record<string, string | number | boolean> = {
    "Skill Level": bot.skillLevel,
    UCI_LimitStrength: bot.uciLimitStrength,
  };
  if (bot.uciLimitStrength && bot.uciElo) {
    options.UCI_Elo = bot.uciElo;
  }
  await engine.setOptions(options);
}

function chooseCandidateMove(lines: EngineLine[], bestMove: string, bot: BotProfile): string {
  const candidates = lines
    .map((line) => line.pv[0])
    .filter((uci): uci is string => Boolean(uci && uci.length >= 4));

  if (candidates.length <= 1 || bot.blunderRate <= 0) {
    return bestMove || candidates[0] || "";
  }

  // Always take forced mate-in-1 if found on line 1
  if (lines[0]?.mate === 1 || lines[0]?.mate === -1) {
    return lines[0].pv[0] || bestMove;
  }

  if (Math.random() >= bot.blunderRate) {
    return candidates[0];
  }

  const pool = candidates.slice(1);
  return pool[Math.floor(Math.random() * pool.length)] || candidates[0];
}

/** Allocate time across the likely remaining moves, with pressure and position variation. */
export function botThinkBudget(bot: BotProfile, format: TimeFormat, remaining: number | null, fen: string): number {
  const board = new Chess(fen);
  const moveNumber = Number(fen.split(" ")[5]);
  const movesRemaining = Math.max(12, 42 - moveNumber * 0.65);
  const legalMoves = board.moves().length;
  const complexity = Math.min(1.3, Math.max(0.65, 0.65 + legalMoves / 65));
  const openingFactor = moveNumber <= 5 ? 0.55 : moveNumber <= 10 ? 0.8 : 1;
  const randomness = 0.55 + Math.random() * 0.9;
  if (remaining === null) return Math.round(2000 * bot.timeUsage * complexity * openingFactor * randomness);
  const reserve = Math.min(remaining * 0.18, Math.max(0.15, (format.initialSeconds ?? 60) * 0.035));
  const allocation = (remaining - reserve) / movesRemaining + format.incrementSeconds * 0.85;
  const seconds = allocation * bot.timeUsage * complexity * openingFactor * randomness;
  return Math.round(Math.max(10, Math.min(seconds * 1000, (remaining - reserve) * 1000)));
}

export async function pickBotMove(
  engine: StockfishEngine,
  fen: string,
  bot: BotProfile,
  budgetMs: number,
  isCancelled: () => boolean
): Promise<string | null> {
  const evalResult = await engine.analyze(fen, {
    movetimeMs: Math.max(10, Math.round(budgetMs * 0.8)),
    depth: bot.depth,
    multipv: bot.multipv,
    isStale: isCancelled,
  });
  if (isCancelled()) return null;

  let uci = chooseCandidateMove(evalResult.lines, evalResult.bestMove, bot);
  if (!uci) {
    const chess = new Chess(fen);
    const legal = chess.moves({ verbose: true });
    if (legal.length === 0) return null;
    const pick = legal[Math.floor(Math.random() * legal.length)];
    uci = pick.from + pick.to + (pick.promotion || "");
  }
  return uci;
}
