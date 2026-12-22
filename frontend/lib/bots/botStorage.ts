import type { ChessComGame } from "@/lib/api";
import type { BotProfile } from "@/lib/bots/botConfig";

const BOT_GAMES_KEY = "chesslysis_bot_games";
const MAX_STORED_BOT_GAMES = 50;

export interface BotGameRecord {
  id: string;
  pgn: string;
  botId: BotProfile["id"];
  botName: string;
  botRating: number;
  botTier: string;
  playerName: string;
  playerUsername?: string;
  playerRating?: number | null;
  playerColor: "white" | "black";
  playerResult: "win" | "loss" | "draw";
  result: "1-0" | "0-1" | "1/2-1/2";
  reason: string;
  timeControl: string;
  timeCategory: string;
  playedAt: number;
}

export function loadBotGames(): BotGameRecord[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(BOT_GAMES_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((g): g is BotGameRecord => Boolean(g && typeof g.id === "string" && typeof g.pgn === "string"))
      .sort((a, b) => (b.playedAt || 0) - (a.playedAt || 0));
  } catch {
    return [];
  }
}

export function saveBotGame(record: BotGameRecord): void {
  if (typeof window === "undefined") return;
  try {
    const existing = loadBotGames().filter((g) => g.id !== record.id);
    const next = [record, ...existing].slice(0, MAX_STORED_BOT_GAMES);
    localStorage.setItem(BOT_GAMES_KEY, JSON.stringify(next));
  } catch {}
}

export function getBotGameById(id: string): BotGameRecord | null {
  return loadBotGames().find((g) => g.id === id) ?? null;
}

export function botGameToChessComGame(record: BotGameRecord): ChessComGame {
  const whiteIsPlayer = record.playerColor === "white";
  return {
    uuid: record.id,
    url: "",
    pgn: record.pgn,
    white: {
      username: whiteIsPlayer ? record.playerName : record.botName,
      rating: whiteIsPlayer ? (record.playerRating ?? null) : record.botRating,
    },
    black: {
      username: whiteIsPlayer ? record.botName : record.playerName,
      rating: whiteIsPlayer ? record.botRating : (record.playerRating ?? null),
    },
    player_color: record.playerColor,
    player_result: record.playerResult,
    result: record.result,
    time_control: record.timeControl,
    time_class: record.timeCategory.toLowerCase(),
    rated: false,
    opening_name: `${record.reason} · vs ${record.botName} (${record.botTier})`,
    end_time: Math.floor(record.playedAt / 1000),
  };
}
