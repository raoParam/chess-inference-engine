"use client";

import type { UnifiedGame } from "@/lib/history/unifiedGames";
import { classifyGameOpeningSequence, getLoadedBookTrie } from "@/lib/openingBook";
import { Chess } from "chess.js";

export interface OpeningAggregate {
  key: string;
  name: string;
  eco: string | null;
  color: "white" | "black";
  games: number;
  wins: number;
  losses: number;
  draws: number;
  winRate: number;
  sampleGames: UnifiedGame[];
  identified: boolean;
}

export interface ColorRepertoire {
  totalGames: number;
  identifiedGames: number;
  entries: OpeningAggregate[];
  mostFrequent: OpeningAggregate | null;
  bestPerforming: OpeningAggregate | null;
  weakestPerforming: OpeningAggregate | null;
}

export interface RepertoireSummary {
  white: ColorRepertoire;
  black: ColorRepertoire;
  totalAnalyzed: number;
  minSampleForPerformance: number;
  earliestMs: number | null;
  latestMs: number | null;
}

export const MIN_OPENING_SAMPLE = 3;

function extractOpeningFromPgn(pgn?: string | null): { name?: string; eco?: string } {
  if (!pgn) return {};
  const openingMatch = pgn.match(/\[Opening\s+"([^"]+)"\]/);
  const ecoMatch = pgn.match(/\[ECO\s+"([^"]+)"\]/);
  const name = openingMatch?.[1] && openingMatch[1] !== "?" ? openingMatch[1] : undefined;
  const eco = ecoMatch?.[1] && ecoMatch[1] !== "?" ? ecoMatch[1] : undefined;
  if (name) return { name, eco };

  const book = getLoadedBookTrie();
  if (book) {
    try {
      const chess = new Chess();
      chess.loadPgn(pgn);
      const ucis = chess.history({ verbose: true }).slice(0, 16).map((m) => m.from + m.to + (m.promotion || ""));
      const classified = classifyGameOpeningSequence(ucis, book).at(-1);
      if (classified?.name && classified.name !== "Theoretical Opening Move") {
        return { name: classified.name, eco: classified.eco || eco };
      }
    } catch {}
  }

  return { eco };
}

export function generalizeOpeningName(raw: string): string {
  let name = raw.replace(/\s+/g, " ").trim();
  if (!name) return "";

  // Drop comma-separated sub-variations (e.g., "Sicilian Defense: Rossolimo Attack, Tal Variation" -> "Sicilian Defense: Rossolimo Attack")
  if (name.includes(",")) {
    name = name.split(",")[0].trim();
  }

  // Drop trailing generic "Normal Variation" / "Main Line" when preceded by a family name
  name = name.replace(/\b(Normal Variation|Main Line)\b/i, "").replace(/[:\s]+$/, "").trim();

  // For space-separated ECO slug names (no colon) with >= 5 words ending in "<Sub> Variation/Line", strip the deep sub-variation
  if (!name.includes(":")) {
    const words = name.split(" ");
    if (words.length >= 5 && /^(Variation|Line|Gambit|Attack)$/i.test(words[words.length - 1])) {
      name = words.slice(0, -2).join(" ");
    }
  }

  return name || raw.trim();
}

function resolveOpening(game: UnifiedGame): { name: string; eco: string | null; identified: boolean } {
  if (game.openingName && game.openingName.trim() && game.openingName !== "Opening unavailable") {
    return { name: generalizeOpeningName(game.openingName), eco: game.eco || null, identified: true };
  }
  const fromPgn = extractOpeningFromPgn(game.pgn);
  if (fromPgn.name) {
    return { name: generalizeOpeningName(fromPgn.name), eco: fromPgn.eco || game.eco || null, identified: true };
  }
  return { name: "Unidentified Opening", eco: fromPgn.eco || game.eco || null, identified: false };
}

function aggregateColor(games: UnifiedGame[], color: "white" | "black"): ColorRepertoire {
  const byColor = games.filter((g) => g.playerColor === color);
  const map = new Map<string, OpeningAggregate>();

  for (const game of byColor) {
    const info = resolveOpening(game);
    const key = info.identified ? `${color}:${info.name.toLowerCase()}` : `${color}:__unidentified__`;
    let agg = map.get(key);
    if (!agg) {
      agg = {
        key,
        name: info.name,
        eco: info.eco,
        color,
        games: 0,
        wins: 0,
        losses: 0,
        draws: 0,
        winRate: 0,
        sampleGames: [],
        identified: info.identified,
      };
      map.set(key, agg);
    }
    if (!agg.eco && info.eco) agg.eco = info.eco;
    agg.games++;
    if (game.result === "win") agg.wins++;
    else if (game.result === "loss") agg.losses++;
    else if (game.result === "draw") agg.draws++;
    agg.sampleGames.push(game);
  }

  const entries = Array.from(map.values()).map((entry) => {
    const decided = entry.wins + entry.losses + entry.draws;
    return {
      ...entry,
      winRate: decided > 0 ? Math.round((entry.wins / decided) * 100) : 0,
      sampleGames: entry.sampleGames.sort((a, b) => b.playedAtMs - a.playedAtMs),
    };
  });

  entries.sort((a, b) => {
    if (a.identified !== b.identified) return a.identified ? -1 : 1;
    return b.games - a.games || b.winRate - a.winRate;
  });

  const identifiedEntries = entries.filter((e) => e.identified);
  const qualified = identifiedEntries.filter((e) => e.games >= MIN_OPENING_SAMPLE);
  const bestPerforming =
    qualified.length > 0
      ? [...qualified].sort((a, b) => b.winRate - a.winRate || b.games - a.games)[0]
      : null;
  const weakestPerforming =
    qualified.length > 1
      ? [...qualified].sort((a, b) => a.winRate - b.winRate || b.games - a.games)[0]
      : null;

  return {
    totalGames: byColor.length,
    identifiedGames: identifiedEntries.reduce((sum, e) => sum + e.games, 0),
    entries,
    mostFrequent: identifiedEntries[0] || null,
    bestPerforming,
    weakestPerforming,
  };
}

export function buildRepertoireSummary(games: UnifiedGame[]): RepertoireSummary {
  const timestamps = games.map((g) => g.playedAtMs).filter((t) => t > 0);
  return {
    white: aggregateColor(games, "white"),
    black: aggregateColor(games, "black"),
    totalAnalyzed: games.length,
    minSampleForPerformance: MIN_OPENING_SAMPLE,
    earliestMs: timestamps.length ? Math.min(...timestamps) : null,
    latestMs: timestamps.length ? Math.max(...timestamps) : null,
  };
}
