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
  drawRate: number;
  lossRate: number;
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
  const ecoUrlMatch = pgn.match(/\[ECOUrl\s+"([^"]+)"\]/);
  const eco = ecoMatch?.[1] && ecoMatch[1] !== "?" ? ecoMatch[1] : undefined;
  const headerName = openingMatch?.[1] && openingMatch[1] !== "?" ? openingMatch[1] : undefined;
  if (headerName) return { name: headerName, eco };

  if (ecoUrlMatch?.[1]) {
    const slug = ecoUrlMatch[1].split("/openings/")[1]?.split("?")[0];
    if (slug) {
      const cleaned = decodeURIComponent(slug)
        .replace(/-\d+\.\.\..*$/, "")
        .replace(/-\d+\..*$/, "")
        .replace(/-/g, " ")
        .trim();
      if (cleaned) return { name: cleaned, eco };
    }
  }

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

// Known opening family prefixes for slug-style names without ":" or "," separators
// (e.g. "Queens Gambit Declined Exchange Variation" -> "Queen's Gambit Declined")
const FAMILY_PREFIXES: Array<[RegExp, string]> = [
  [/^queen'?s gambit declined\b/i, "Queen's Gambit Declined"],
  [/^queen'?s gambit accepted\b/i, "Queen's Gambit Accepted"],
  [/^queen'?s gambit\b/i, "Queen's Gambit"],
  [/^queen'?s indian defense\b/i, "Queen's Indian Defense"],
  [/^king'?s indian defense\b/i, "King's Indian Defense"],
  [/^king'?s indian attack\b/i, "King's Indian Attack"],
  [/^king'?s gambit\b/i, "King's Gambit"],
  [/^nimzo[\s-]indian defense\b/i, "Nimzo-Indian Defense"],
  [/^gr[uü]nfeld defense\b/i, "Grünfeld Defense"],
  [/^slav defense\b/i, "Slav Defense"],
  [/^semi[\s-]slav defense\b/i, "Semi-Slav Defense"],
  [/^sicilian defense\b/i, "Sicilian Defense"],
  [/^french defense\b/i, "French Defense"],
  [/^caro[\s-]kann defense\b/i, "Caro-Kann Defense"],
  [/^ruy l[oó]pez\b/i, "Ruy López"],
  [/^italian game\b/i, "Italian Game"],
  [/^scotch game\b/i, "Scotch Game"],
  [/^london system\b/i, "London System"],
  [/^scandinavian defense\b/i, "Scandinavian Defense"],
  [/^petrov'?s? defense\b/i, "Petrov's Defense"],
  [/^pirc defense\b/i, "Pirc Defense"],
  [/^modern defense\b/i, "Modern Defense"],
  [/^alekhine'?s? defense\b/i, "Alekhine's Defense"],
  [/^philidor defense\b/i, "Philidor Defense"],
  [/^vienna game\b/i, "Vienna Game"],
  [/^four knights game\b/i, "Four Knights Game"],
  [/^english opening\b/i, "English Opening"],
  [/^reti opening\b/i, "Réti Opening"],
  [/^r[eé]ti opening\b/i, "Réti Opening"],
  [/^dutch defense\b/i, "Dutch Defense"],
  [/^benoni defense\b/i, "Benoni Defense"],
  [/^benko gambit\b/i, "Benko Gambit"],
  [/^catalan opening\b/i, "Catalan Opening"],
  [/^bird'?s? opening\b/i, "Bird's Opening"],
  [/^nimzowitsch[\s-]larsen attack\b/i, "Nimzowitsch-Larsen Attack"],
  [/^trompowsky attack\b/i, "Trompowsky Attack"],
  [/^torre attack\b/i, "Torre Attack"],
  [/^colle system\b/i, "Colle System"],
  [/^bogo[\s-]indian defense\b/i, "Bogo-Indian Defense"],
  [/^old indian defense\b/i, "Old Indian Defense"],
  [/^tarrasch defense\b/i, "Tarrasch Defense"],
  [/^chigorin defense\b/i, "Chigorin Defense"],
  [/^albin counter[\s-]?gambit\b/i, "Albin Countergambit"],
  [/^englund gambit\b/i, "Englund Gambit"],
  [/^stafford gambit\b/i, "Stafford Gambit"],
  [/^evans gambit\b/i, "Evans Gambit"],
  [/^danish gambit\b/i, "Danish Gambit"],
  [/^smith[\s-]morra gambit\b/i, "Smith-Morra Gambit"],
  [/^owen'?s? defense\b/i, "Owen's Defense"],
  [/^van'?t kruijs opening\b/i, "Van't Kruijs Opening"],
  [/^grob'?s? attack\b/i, "Grob's Attack"],
  [/^polish opening\b/i, "Polish Opening"],
  [/^center game\b/i, "Center Game"],
  [/^bishop'?s? opening\b/i, "Bishop's Opening"],
  [/^king'?s pawn opening\b/i, "King's Pawn Opening"],
  [/^queen'?s pawn opening\b/i, "Queen's Pawn Opening"],
  [/^closed game\b/i, "Closed Game"],
  [/^open game\b/i, "Open Game"],
];

export function generalizeOpeningName(raw: string): string {
  let name = raw
    .replace(/\s+/g, " ")
    .replace(/\.{2,}.*$/, "")
    .trim();
  if (!name) return "";

  // Drop anything after ":" or "," so deep variations collapse into the parent opening family.
  // E.g. "Queen's Gambit Declined: Ragozin Defense, Vienna Variation" -> "Queen's Gambit Declined"
  // while keeping "Slav Defense" distinct from "Queen's Gambit Declined".
  if (name.includes(":")) name = name.split(":")[0].trim();
  if (name.includes(",")) name = name.split(",")[0].trim();
  if (name.includes(" - ")) name = name.split(" - ")[0].trim();

  // Match canonical family prefixes (handles Chess.com slug titles without punctuation)
  for (const [pattern, canonical] of FAMILY_PREFIXES) {
    if (pattern.test(name)) return canonical;
  }

  // Fallback: drop trailing generic suffixes
  name = name
    .replace(/\b(Normal Variation|Main Line|Modern Line|Classical Variation|Exchange Variation|Advance Variation)\b.*$/i, "")
    .replace(/[:\-\s]+$/, "")
    .trim();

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
        drawRate: 0,
        lossRate: 0,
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
    // Keep up to 25 most recent sample games per opening for fast browsing
    if (agg.sampleGames.length < 25) {
      agg.sampleGames.push(game);
    }
  }

  const entries = Array.from(map.values()).map((entry) => {
    const decided = entry.wins + entry.losses + entry.draws;
    return {
      ...entry,
      winRate: decided > 0 ? Math.round((entry.wins / decided) * 100) : 0,
      drawRate: decided > 0 ? Math.round((entry.draws / decided) * 100) : 0,
      lossRate: decided > 0 ? Math.round((entry.losses / decided) * 100) : 0,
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
