"use client";

import { Chess } from "chess.js";
import { getCurrentLearningIdentity, getLearningIdentity, toLocalDateKey } from "@/lib/streak/learningStreak";

export function formatPuzzleTheme(theme: string): string {
  return theme
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export interface LichessDailyPuzzleResponse {
  game: {
    id: string;
    perf?: { key?: string; name?: string };
    players?: Array<{ name: string; color: "white" | "black"; rating?: number }>;
    pgn: string;
    clock?: string;
  };
  puzzle: {
    id: string;
    rating: number;
    plays?: number;
    solution: string[];
    themes: string[];
    fen?: string;
    lastMove?: string;
    initialPly: number;
  };
}

export type PuzzleStatus = "unattempted" | "attempted" | "assisted" | "solved";

export interface PuzzleProgress {
  puzzleId: string;
  dateKey: string;
  status: PuzzleStatus;
  usedHint: boolean;
  revealedSolution: boolean;
  mistakes: number;
}

export interface ReconstructedPuzzle {
  id: string;
  rating: number;
  themes: string[];
  solution: string[];
  initialFen: string;
  playerColor: "white" | "black";
  initialLastMove?: { from: string; to: string };
  gameUrl: string;
  trainingUrl: string;
}

const PUZZLE_CACHE_KEY = "chesslysis_daily_puzzle_v1";
const PUZZLE_PROGRESS_KEY = "chesslysis_daily_puzzle_progress_v1";

export function reconstructDailyPuzzle(data: LichessDailyPuzzleResponse): ReconstructedPuzzle {
  const chess = new Chess();
  const tokens = (data.game?.pgn || "").trim().split(/\s+/).filter(Boolean);
  const targetPlies = Math.min(tokens.length, Math.max(0, data.puzzle.initialPly + 1));

  let lastMove: { from: string; to: string } | undefined;
  for (let i = 0; i < targetPlies; i++) {
    try {
      const mv = chess.move(tokens[i]);
      if (!mv) break;
      lastMove = { from: mv.from, to: mv.to };
    } catch {
      break;
    }
  }

  // Fallback to provided FEN/lastMove if PGN replay didn't reach the expected ply
  if (data.puzzle.fen && chess.fen() !== data.puzzle.fen && targetPlies === 0) {
    chess.load(data.puzzle.fen);
    if (data.puzzle.lastMove && data.puzzle.lastMove.length >= 4) {
      lastMove = {
        from: data.puzzle.lastMove.slice(0, 2),
        to: data.puzzle.lastMove.slice(2, 4),
      };
    }
  }

  const initialFen = chess.fen();
  const playerColor: "white" | "black" = chess.turn() === "w" ? "white" : "black";

  return {
    id: data.puzzle.id,
    rating: data.puzzle.rating,
    themes: data.puzzle.themes || [],
    solution: data.puzzle.solution || [],
    initialFen,
    playerColor,
    initialLastMove: lastMove,
    gameUrl: `https://lichess.org/${data.game.id}`,
    trainingUrl: `https://lichess.org/training/${data.puzzle.id}`,
  };
}

export function getCachedDailyPuzzle(): LichessDailyPuzzleResponse | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(PUZZLE_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { dateKey?: string; data?: LichessDailyPuzzleResponse };
    if (parsed.dateKey === toLocalDateKey() && parsed.data?.puzzle?.id) {
      return parsed.data;
    }
    return null;
  } catch {
    return null;
  }
}

export async function fetchDailyPuzzle(forceRefresh = false): Promise<LichessDailyPuzzleResponse> {
  if (!forceRefresh) {
    const cached = getCachedDailyPuzzle();
    if (cached) return cached;
  }

  const res = await fetch("https://lichess.org/api/puzzle/daily", {
    headers: { Accept: "application/json" },
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Lichess daily puzzle unavailable (HTTP ${res.status}).`);
  }
  const data = (await res.json()) as LichessDailyPuzzleResponse;
  if (!data?.puzzle?.id || !Array.isArray(data.puzzle.solution) || data.puzzle.solution.length === 0) {
    throw new Error("Received invalid puzzle data from Lichess.");
  }

  try {
    localStorage.setItem(
      PUZZLE_CACHE_KEY,
      JSON.stringify({ dateKey: toLocalDateKey(), data })
    );
  } catch {}

  return data;
}

export function loadPuzzleProgress(puzzleId: string, username?: string | null): PuzzleProgress {
  const defaultProgress: PuzzleProgress = {
    puzzleId,
    dateKey: toLocalDateKey(),
    status: "unattempted",
    usedHint: false,
    revealedSolution: false,
    mistakes: 0,
  };
  if (typeof window === "undefined") return defaultProgress;
  try {
    const raw = localStorage.getItem(PUZZLE_PROGRESS_KEY);
    if (!raw) return defaultProgress;
    const parsed = JSON.parse(raw) as Record<string, PuzzleProgress>;
    const identity = username !== undefined ? getLearningIdentity(username) : getCurrentLearningIdentity();
    return parsed[`${identity}|${puzzleId}`] || defaultProgress;
  } catch {
    return defaultProgress;
  }
}

export function savePuzzleProgress(progress: PuzzleProgress, username?: string | null): void {
  if (typeof window === "undefined") return;
  try {
    const raw = localStorage.getItem(PUZZLE_PROGRESS_KEY);
    const parsed = raw ? (JSON.parse(raw) as Record<string, PuzzleProgress>) : {};
    const identity = username !== undefined ? getLearningIdentity(username) : getCurrentLearningIdentity();
    const keys = Object.keys(parsed);
    if (keys.length > 60) {
      delete parsed[keys[0]];
    }
    parsed[`${identity}|${progress.puzzleId}`] = progress;
    localStorage.setItem(PUZZLE_PROGRESS_KEY, JSON.stringify(parsed));
  } catch {}
}
