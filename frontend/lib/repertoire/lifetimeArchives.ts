"use client";

import type { UnifiedGame } from "@/lib/history/unifiedGames";
import { formatTimeControlLabel } from "@/lib/history/unifiedGames";
import { generalizeOpeningName } from "./openingStats";

const CACHE_PREFIX = "chesslysis_lifetime_games_v1:";
const CACHE_TTL_MS = 1000 * 60 * 60 * 6; // 6 hours

interface CachedArchivePayload {
  fetchedAt: number;
  archiveCount: number;
  games: UnifiedGame[];
}

interface RawChessComApiGame {
  uuid?: string;
  url?: string;
  end_time?: number;
  time_class?: string;
  time_control?: string;
  rated?: boolean;
  pgn?: string;
  fen?: string;
  white?: { username?: string; rating?: number; result?: string };
  black?: { username?: string; rating?: number; result?: string };
}

function resultFromChessCom(raw?: string): "win" | "loss" | "draw" | "unknown" {
  if (!raw) return "unknown";
  if (raw === "win") return "win";
  if (["agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"].includes(raw)) {
    return "draw";
  }
  if (["checkmated", "timeout", "resigned", "abandoned", "lose"].includes(raw)) {
    return "loss";
  }
  return "unknown";
}

function parseOpeningFromHeaders(pgn?: string): { name?: string; eco?: string } {
  if (!pgn) return {};
  const ecoMatch = pgn.match(/\[ECO\s+"([^"]+)"\]/);
  const eco = ecoMatch?.[1] && ecoMatch[1] !== "?" ? ecoMatch[1] : undefined;
  const openingMatch = pgn.match(/\[Opening\s+"([^"]+)"\]/);
  if (openingMatch?.[1] && openingMatch[1] !== "?") {
    return { name: generalizeOpeningName(openingMatch[1]), eco };
  }
  const urlMatch = pgn.match(/\[ECOUrl\s+"([^"]+)"\]/);
  if (urlMatch?.[1]) {
    const slug = urlMatch[1].split("/openings/")[1]?.split("?")[0];
    if (slug) {
      const decoded = decodeURIComponent(slug)
        .replace(/-\d+\.\.\..*$/, "")
        .replace(/-\d+\..*$/, "")
        .replace(/-/g, " ")
        .trim();
      if (decoded) return { name: generalizeOpeningName(decoded), eco };
    }
  }
  return { eco };
}

function toLightweightUnifiedGame(g: RawChessComApiGame, activeUserLower: string): UnifiedGame | null {
  const whiteName = g.white?.username || "";
  const blackName = g.black?.username || "";
  if (!whiteName || !blackName) return null;
  const isWhite = whiteName.toLowerCase() === activeUserLower;
  const own = isWhite ? g.white! : g.black!;
  const opp = isWhite ? g.black! : g.white!;
  const res = resultFromChessCom(own.result);
  const id = g.uuid || g.url?.split("/").pop() || `${g.end_time}-${whiteName}-${blackName}`;
  const opening = parseOpeningFromHeaders(g.pgn);

  return {
    uid: `chesscom:${id}`,
    sourceId: id,
    source: "chesscom",
    playedAtMs: (g.end_time || 0) * 1000,
    playerName: own.username || activeUserLower,
    playerColor: isWhite ? "white" : "black",
    playerRating: own.rating ?? null,
    opponentName: opp.username || "Opponent",
    opponentRating: opp.rating ?? null,
    result: res,
    scoreLabel: res === "draw" ? "½–½" : res === "win" ? (isWhite ? "1–0" : "0–1") : res === "loss" ? (isWhite ? "0–1" : "1–0") : "—",
    timeClass: (g.time_class || "standard").toLowerCase(),
    timeControlRaw: g.time_control,
    timeControlLabel: formatTimeControlLabel(g.time_control),
    openingName: opening.name || null,
    eco: opening.eco || null,
    pgn: null, // omitted in lifetime cache to keep localStorage lightweight
    fen: g.fen || null,
    rated: Boolean(g.rated),
  };
}

export function readCachedLifetimeGames(username: string): CachedArchivePayload | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(`${CACHE_PREFIX}${username.toLowerCase()}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as CachedArchivePayload;
    if (!Array.isArray(parsed?.games)) return null;
    return parsed;
  } catch {
    return null;
  }
}

export async function fetchLifetimeChessComGames(
  username: string,
  options?: {
    forceRefresh?: boolean;
    onProgress?: (loaded: number, total: number) => void;
    signal?: AbortSignal;
  }
): Promise<{ games: UnifiedGame[]; archiveCount: number; fromCache: boolean }> {
  const key = username.trim().toLowerCase();
  if (!key) return { games: [], archiveCount: 0, fromCache: false };

  const cached = readCachedLifetimeGames(key);
  if (cached && !options?.forceRefresh && Date.now() - cached.fetchedAt < CACHE_TTL_MS) {
    return { games: cached.games, archiveCount: cached.archiveCount, fromCache: true };
  }

  const archivesRes = await fetch(
    `https://api.chess.com/pub/player/${encodeURIComponent(key)}/games/archives`,
    { signal: options?.signal }
  );
  if (!archivesRes.ok) {
    if (cached) return { games: cached.games, archiveCount: cached.archiveCount, fromCache: true };
    throw new Error("Could not load Chess.com game archives.");
  }
  const archivesJson = (await archivesRes.json()) as { archives?: string[] };
  const archiveUrls = Array.isArray(archivesJson.archives) ? archivesJson.archives : [];
  if (archiveUrls.length === 0) return { games: [], archiveCount: 0, fromCache: false };

  const ordered = [...archiveUrls].reverse(); // newest first
  const total = ordered.length;
  let loaded = 0;
  const dedup = new Map<string, UnifiedGame>();

  const concurrency = 4;
  let cursor = 0;

  async function worker() {
    while (cursor < ordered.length) {
      if (options?.signal?.aborted) return;
      const url = ordered[cursor++];
      try {
        const res = await fetch(url, { signal: options?.signal });
        if (res.ok) {
          const json = (await res.json()) as { games?: RawChessComApiGame[] };
          for (const g of json.games || []) {
            const normalized = toLightweightUnifiedGame(g, key);
            if (normalized && !dedup.has(normalized.uid)) {
              dedup.set(normalized.uid, normalized);
            }
          }
        }
      } catch {
        // Ignore single-month transient failure so the rest of lifetime history still loads
      } finally {
        loaded++;
        options?.onProgress?.(loaded, total);
      }
    }
  }

  await Promise.all(Array.from({ length: Math.min(concurrency, ordered.length) }, () => worker()));
  const games = Array.from(dedup.values()).sort((a, b) => b.playedAtMs - a.playedAtMs);

  // Store compact cache (cap at 2500 games to stay well within localStorage limits)
  try {
    const payload: CachedArchivePayload = {
      fetchedAt: Date.now(),
      archiveCount: total,
      games: games.slice(0, 2500),
    };
    localStorage.setItem(`${CACHE_PREFIX}${key}`, JSON.stringify(payload));
  } catch {}

  return { games, archiveCount: total, fromCache: false };
}
