import { Chess } from "chess.js";
import type { AnalysisPlayer } from "@/components/AnalysisWorkspace";

interface GameMeta {
  pgn?: string;
  white?: { username: string; rating?: number | null };
  black?: { username: string; rating?: number | null };
  openingName?: string | null;
  openingEco?: string | null;
}

function known(value?: string) {
  return value && value !== "?" && value !== "-" ? value : undefined;
}

function formatClock(seconds: number) {
  const total = Math.floor(Math.max(0, seconds));
  const minutes = Math.floor(total / 60);
  const remainder = String(total % 60).padStart(2, "0");
  return `${String(minutes).padStart(2, "0")}:${remainder}`;
}

export function formatClockReading(reading: string) {
  const seconds = reading.split(":").reduce((total, part) => total * 60 + Number(part), 0);
  return Number.isFinite(seconds) ? formatClock(seconds) : undefined;
}

export function readAnalysisPlayers(meta: GameMeta) {
  const chess = new Chess();
  try { if (meta.pgn) chess.loadPgn(meta.pgn); } catch {}
  const headers = chess.getHeaders();
  const white: AnalysisPlayer = { name: meta.white?.username || known(headers.White) || "White", rating: meta.white?.rating ?? known(headers.WhiteElo) };
  const black: AnalysisPlayer = { name: meta.black?.username || known(headers.Black) || "Black", rating: meta.black?.rating ?? known(headers.BlackElo) };
  const startTime = headers.TimeControl?.match(/^(\d+)(?:\+\d+)?$/);
  const initial = startTime ? formatClock(Number(startTime[1])) : undefined;
  const clocks: { white?: string; black?: string }[] = [{ white: initial, black: initial }];
  const comments = new Map(chess.getComments().map(comment => [comment.fen, comment.comment]));
  for (const move of chess.history({ verbose: true })) {
    const prior = clocks[clocks.length - 1];
    const clock = comments.get(move.after)?.match(/\[%clk\s+(\d+:\d{2}(?::\d{2})?(?:\.\d+)?)\]/i)?.[1];
    const side = move.color === "w" ? "white" : "black";
    clocks.push({ ...prior, [side]: clock ? formatClockReading(clock) : undefined });
  }

  const opening = {
    name: known(meta.openingName || undefined) || known(headers.Opening),
    eco: known(meta.openingEco || undefined) || known(headers.ECO),
  };
  return { white, black, clocks, opening };
}
