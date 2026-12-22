"use client";

import type { AppRouterInstance } from "next/dist/shared/lib/app-router-context.shared-runtime";
import { getChessComGame, type ChessComGame } from "@/lib/api";
import type { BotGameRecord } from "@/lib/bots/botStorage";
import { getFallbackAvatarUrl } from "@/lib/avatars";

export type GameSource = "chesscom" | "bot";

export interface UnifiedGame {
  uid: string;
  sourceId: string;
  source: GameSource;
  playedAtMs: number;
  playerName: string;
  playerColor: "white" | "black";
  playerRating?: number | null;
  opponentName: string;
  opponentRating?: number | null;
  opponentAvatar?: string | null;
  result: "win" | "loss" | "draw" | "unknown";
  scoreLabel: string;
  timeClass: string;
  timeControlRaw?: string | null;
  timeControlLabel: string;
  openingName?: string | null;
  eco?: string | null;
  pgn?: string | null;
  fen?: string | null;
  rated: boolean;
  botId?: string;
  botTier?: string;
  rawChessCom?: ChessComGame;
  rawBot?: BotGameRecord;
}

export function formatTimeControlLabel(control?: string | null): string {
  if (!control || control === "-") return "Untimed";
  if (control.includes("/")) {
    const [moves, seconds] = control.split("/").map(Number);
    return moves > 0 && seconds > 0 ? `${Math.round(seconds / 86400)}d / move` : control;
  }
  const [base, increment = 0] = control.split("+").map(Number);
  if (!Number.isFinite(base) || !Number.isFinite(increment)) return control;
  const duration = base % 60 === 0 ? `${base / 60} min` : `${base}s`;
  return increment ? `${duration} + ${increment}s` : duration;
}

function normalizeChessComGame(game: ChessComGame, username?: string | null): UnifiedGame {
  const isWhite = game.player_color
    ? game.player_color === "white"
    : Boolean(username && game.white.username.toLowerCase() === username.toLowerCase());
  const own = isWhite ? game.white : game.black;
  const opponent = isWhite ? game.black : game.white;
  const result = game.player_result;
  const scoreLabel =
    result === "draw" || game.result === "1/2-1/2"
      ? "½–½"
      : game.result === "1-0" || game.result === "0-1"
        ? game.result.replace("-", "–")
        : result === "win" || result === "loss"
          ? isWhite === (result === "win")
            ? "1–0"
            : "0–1"
          : "—";

  return {
    uid: `chesscom:${game.uuid}`,
    sourceId: game.uuid,
    source: "chesscom",
    playedAtMs: (game.end_time || 0) * 1000,
    playerName: own.username,
    playerColor: isWhite ? "white" : "black",
    playerRating: own.rating ?? null,
    opponentName: opponent.username,
    opponentRating: opponent.rating ?? null,
    result,
    scoreLabel,
    timeClass: (game.time_class || "standard").toLowerCase(),
    timeControlRaw: game.time_control,
    timeControlLabel: formatTimeControlLabel(game.time_control),
    openingName: game.opening_name,
    eco: game.eco,
    pgn: game.pgn,
    fen: game.fen,
    rated: Boolean(game.rated),
    rawChessCom: game,
  };
}

function normalizeBotGame(record: BotGameRecord): UnifiedGame {
  return {
    uid: `bot:${record.id}`,
    sourceId: record.id,
    source: "bot",
    playedAtMs: record.playedAt || 0,
    playerName: record.playerName,
    playerColor: record.playerColor,
    playerRating: record.playerRating ?? null,
    opponentName: record.botName,
    opponentRating: record.botRating,
    opponentAvatar: `/bots/${record.botName}.png`,
    result: record.playerResult,
    scoreLabel: record.result.replace("-", "–"),
    timeClass: record.timeCategory.toLowerCase(),
    timeControlRaw: record.timeControl,
    timeControlLabel: formatTimeControlLabel(record.timeControl),
    openingName: undefined,
    eco: undefined,
    pgn: record.pgn,
    rated: false,
    botId: record.botId,
    botTier: record.botTier,
    rawBot: record,
  };
}

export function mergeUnifiedGames(
  chessComGames: ChessComGame[],
  botGames: BotGameRecord[],
  username?: string | null
): UnifiedGame[] {
  const activeKey = username?.trim().toLowerCase() || null;
  const map = new Map<string, UnifiedGame>();

  for (const g of chessComGames) {
    // Strictly isolate Chess.com games to the currently active account
    if (activeKey) {
      const w = g.white?.username?.toLowerCase();
      const b = g.black?.username?.toLowerCase();
      if (w !== activeKey && b !== activeKey) continue;
    }
    const normalized = normalizeChessComGame(g, username);
    if (!map.has(normalized.uid)) map.set(normalized.uid, normalized);
  }

  for (const b of botGames) {
    // Keep bot games scoped to the active account (or guest games when logged out)
    const botOwner = b.playerUsername?.trim().toLowerCase() || null;
    if (activeKey) {
      if (botOwner !== activeKey) continue;
    } else if (botOwner) {
      continue;
    }
    const normalized = normalizeBotGame(b);
    if (!map.has(normalized.uid)) map.set(normalized.uid, normalized);
  }

  return Array.from(map.values()).sort((a, b) => b.playedAtMs - a.playedAtMs);
}

export async function openUnifiedGame(
  game: UnifiedGame,
  router: AppRouterInstance
): Promise<void> {
  if (game.source === "bot" && game.rawBot) {
    const record = game.rawBot;
    const whiteIsPlayer = record.playerColor === "white";
    const playerAvatar = getFallbackAvatarUrl(record.playerUsername || record.playerName);
    sessionStorage.setItem(
      "analysis_meta",
      JSON.stringify({
        pgn: record.pgn,
        gameId: record.id,
        chessComGameUuid: record.id,
        isBotGame: true,
        useLlm: true,
        userProvider: "gemini",
        isFast: true,
        white: {
          username: whiteIsPlayer ? record.playerName : `${record.botName} (Bot)`,
          rating: whiteIsPlayer ? (record.playerRating ?? undefined) : record.botRating,
          avatar: whiteIsPlayer ? playerAvatar : `/bots/${record.botName}.png`,
        },
        black: {
          username: whiteIsPlayer ? `${record.botName} (Bot)` : record.playerName,
          rating: whiteIsPlayer ? record.botRating : (record.playerRating ?? undefined),
          avatar: whiteIsPlayer ? `/bots/${record.botName}.png` : playerAvatar,
        },
      })
    );
    sessionStorage.removeItem("current_game_analysis");
    router.push(`/analyse/${encodeURIComponent(record.id)}`);
    return;
  }

  const raw = game.rawChessCom;
  if (!raw) throw new Error("Game data unavailable.");
  const pgn = raw.pgn || (await getChessComGame(raw.uuid)).pgn;
  if (!pgn) throw new Error("Game moves are unavailable. Sync the archive and try again.");
  sessionStorage.setItem(
    "analysis_meta",
    JSON.stringify({
      pgn,
      useLlm: true,
      userProvider: "gemini",
      isFast: true,
      chessComGameUuid: raw.uuid,
      gameId: raw.uuid,
      white: raw.white,
      black: raw.black,
      openingName: raw.opening_name,
      openingEco: raw.eco,
    })
  );
  sessionStorage.removeItem("current_game_analysis");
  router.push(`/analyse/${encodeURIComponent(raw.uuid)}`);
}
