"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Chess } from "chess.js";
import NavigationShell from "@/components/NavigationShell";
import { useChessCom } from "@/lib/ChessComContext";
import { getChessComGame, type ChessComGame } from "@/lib/api";
import {
  getLatestAnalysis,
  subscribeAnalysisStatus,
  type StoredAnalysisStatus,
} from "@/lib/analysisStorage";
import { SVG_PIECES, type PieceCode } from "@/lib/pieces/ChessPieceSvg";

function getPreviewFen(game: ChessComGame): string | null {
  if (!game.pgn) return null;
  try {
    const chess = new Chess();
    chess.loadPgn(game.pgn);
    return chess.fen();
  } catch {
    return null;
  }
}

const MiniBoard = React.memo(function MiniBoard({ game }: { game: ChessComGame }) {
  const fen = getPreviewFen(game);
  if (!fen) {
    return (
      <div className="aspect-square rounded-lg bg-[#1b1a17] border border-[#363430] flex items-center justify-center text-[#68655e] text-xs">
        Preview unavailable
      </div>
    );
  }
  const chess = new Chess(fen);
  const board = chess.board();
  return (
    <div className="aspect-square rounded-lg overflow-hidden border border-[#363430] grid grid-cols-8">
      {board.flat().map((piece, index) => {
        const row = Math.floor(index / 8);
        const col = index % 8;
        const light = (row + col) % 2 === 0;
        const code = piece ? (`${piece.color}${piece.type}` as PieceCode) : null;
        const PieceSvg = code ? SVG_PIECES[code] : null;
        return (
          <div
            key={index}
            className={`flex items-center justify-center overflow-hidden ${
              light ? "bg-[#eeeed2]" : "bg-[#779952]"
            }`}
          >
            {PieceSvg ? <PieceSvg className="w-full h-full" /> : null}
          </div>
        );
      })}
    </div>
  );
});

function formatDate(endTime?: number | null) {
  if (!endTime) return null;
  const date = new Date(endTime * 1000);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

function formatTimeControl(timeControl?: string | null) {
  if (!timeControl) return null;
  if (!/^\d+$/.test(timeControl)) return timeControl;
  const seconds = Number(timeControl);
  if (seconds >= 60) return `${Math.floor(seconds / 60)}+${seconds % 60}`;
  return `${seconds} sec`;
}

export default function HomePage(): React.JSX.Element {
  const router = useRouter();
  const {
    profile,
    username,
    games,
    isRestoring,
    isSyncing,
    error,
    selectedYear,
    selectedMonth,
    sync,
  } = useChessCom();
  const [resultFilter, setResultFilter] = useState<"all" | "win" | "loss" | "draw">("all");
  const [timeFilter, setTimeFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [visibleCount, setVisibleCount] = useState(12);
  const [analysisStatuses, setAnalysisStatuses] = useState<Record<string, StoredAnalysisStatus>>({});
  const openingGamesRef = React.useRef<Set<string>>(new Set());
  const [archiveMonth, setArchiveMonth] = useState(() => {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  });

  const filteredGames = useMemo(() => {
    const query = search.trim().toLowerCase();
    return games.filter((game) => {
      if (resultFilter !== "all" && game.player_result !== resultFilter) return false;
      if (timeFilter !== "all" && game.time_class !== timeFilter) return false;
      if (query) {
        const opponent = game.white.username.toLowerCase() === username?.toLowerCase()
          ? game.black.username
          : game.white.username;
        if (!opponent?.toLowerCase().includes(query)) return false;
      }
      return true;
    });
  }, [games, resultFilter, timeFilter, search, username]);

  const stats = useMemo(() => {
    const wins = games.filter((game) => game.player_result === "win").length;
    const losses = games.filter((game) => game.player_result === "loss").length;
    const draws = games.filter((game) => game.player_result === "draw").length;
    const denominator = wins + losses + draws;
    return {
      wins,
      losses,
      draws,
      winRate: denominator ? Math.round((wins / denominator) * 100) : null,
    };
  }, [games]);

  useEffect(() => {
    let cancelled = false;
    const refresh = async () => {
      const entries = await Promise.all(
        games.map(async (game) => [game.uuid, await getLatestAnalysis(game.uuid)] as const)
      );
      if (cancelled) return;
      setAnalysisStatuses(Object.fromEntries(
        entries
          .filter(([, record]) => record?.status)
          .map(([uuid, record]) => [uuid, record!.status])
      ));
    };
    void refresh();
    return () => { cancelled = true; };
  }, [games]);

  useEffect(() => subscribeAnalysisStatus((gameUuid, status) => {
    setAnalysisStatuses((current) => ({ ...current, [gameUuid]: status }));
  }), []);

  const openGame = async (game: ChessComGame) => {
    if (openingGamesRef.current.has(game.uuid)) return;
    openingGamesRef.current.add(game.uuid);
    let pgn = game.pgn;
    if (!pgn) {
      try {
        const retrieved = await getChessComGame(game.uuid);
        pgn = retrieved.pgn;
      } catch {
        openingGamesRef.current.delete(game.uuid);
        return;
      }
    }
    if (!pgn) {
      openingGamesRef.current.delete(game.uuid);
      return;
    }
    sessionStorage.setItem(
      "analysis_meta",
      JSON.stringify({ pgn, useLlm: true, userProvider: "gemini", isFast: true, chessComGameUuid: game.uuid })
    );
    router.push(`/analyse/${encodeURIComponent(game.uuid)}`);
    openingGamesRef.current.delete(game.uuid);
  };

  const timeClasses = Array.from(new Set(games.map((g) => g.time_class).filter(Boolean))) as string[];

  return (
    <NavigationShell>
      <div className="w-full max-w-7xl mx-auto p-4 sm:p-6 lg:p-8 flex flex-col gap-6">
        {isRestoring ? (
          <div className="h-64 rounded-2xl border border-[#363430] bg-[#262522] animate-pulse" />
        ) : !profile || !username ? (
          <div className="min-h-[calc(100vh-8rem)] flex items-center justify-center">
            <div className="w-full max-w-xl rounded-2xl border border-[#363430] bg-[#262522] p-6 sm:p-8 text-center">
              <div className="w-14 h-14 mx-auto rounded-2xl bg-[#81b64c]/15 border border-[#81b64c]/30 flex items-center justify-center text-2xl text-[#81b64c]">
                ♞
              </div>
              <h1 className="mt-5 text-2xl sm:text-3xl font-black text-white">Build your Game Library</h1>
              <p className="mt-3 text-sm text-[#aaa79f] leading-relaxed">
                Connect a public Chess.com username to retrieve recent games and review your play in Chesslysis.
                No password or account login is required.
              </p>
              <Link
                href="/profile"
                className="inline-flex mt-6 px-5 py-3 rounded-xl bg-[#81b64c] hover:bg-[#72a342] text-white text-sm font-bold"
              >
                Connect Chess.com profile
              </Link>
              <p className="mt-4 text-xs text-[#77746d]">
                Chesslysis is independent and is not affiliated with Chess.com.
              </p>
            </div>
          </div>
        ) : (
          <>
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#81b64c]">Chess.com Library</p>
                <h1 className="mt-1 text-2xl sm:text-3xl font-extrabold text-white">Game Library</h1>
              </div>
              <div className="flex items-center gap-3">
                {profile.avatar ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={profile.avatar} alt="" className="w-9 h-9 rounded-lg object-cover border border-[#484541]" />
                ) : (
                  <div className="w-9 h-9 rounded-lg bg-[#363430] flex items-center justify-center font-bold text-[#81b64c]">
                    {username.charAt(0).toUpperCase()}
                  </div>
                )}
                <input
                  type="month"
                  value={archiveMonth}
                  onChange={(event) => {
                    const value = event.target.value;
                    if (!value) return;
                    setArchiveMonth(value);
                    const [year, month] = value.split("-").map(Number);
                    void sync(year, month);
                  }}
                  aria-label="Game archive month"
                  className="h-[40px] rounded-xl border border-[#363430] bg-[#262522] px-3 text-xs text-white outline-none focus:border-[#81b64c]"
                />
                <button
                  type="button"
                  onClick={() => { void sync(); }}
                  disabled={isSyncing}
                  className="px-4 py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 text-sm font-bold text-white"
                >
                  {isSyncing ? "Syncing…" : "Sync Recent Games"}
                </button>
              </div>
            </div>

            {error && (
              <div className="rounded-xl border border-red-500/30 bg-red-950/30 px-4 py-3 text-sm text-red-200">
                {error}
              </div>
            )}

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="rounded-xl border border-[#363430] bg-[#262522] p-4">
                <p className="text-xs text-[#9e9b94]">Games retrieved</p>
                <p className="mt-1 text-2xl font-black text-white">{games.length}</p>
              </div>
              <div className="rounded-xl border border-[#363430] bg-[#262522] p-4">
                <p className="text-xs text-[#9e9b94]">Wins</p>
                <p className="mt-1 text-2xl font-black text-[#81b64c]">{stats.wins}</p>
              </div>
              <div className="rounded-xl border border-[#363430] bg-[#262522] p-4">
                <p className="text-xs text-[#9e9b94]">Losses / draws</p>
                <p className="mt-1 text-2xl font-black text-white">{stats.losses} / {stats.draws}</p>
              </div>
              <div className="rounded-xl border border-[#363430] bg-[#262522] p-4">
                <p className="text-xs text-[#9e9b94]">Win rate</p>
                <p className="mt-1 text-2xl font-black text-white">{stats.winRate === null ? "—" : `${stats.winRate}%`}</p>
              </div>
            </div>

            <div className="flex flex-col lg:flex-row gap-3 items-stretch lg:items-center">
              <div className="flex items-center gap-1.5 p-1 rounded-xl bg-[#262522] border border-[#363430] w-fit">
                {([
                  ["all", "All"],
                  ["win", "Wins"],
                  ["loss", "Losses"],
                  ["draw", "Draws"],
                ] as const).map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    onClick={() => { setResultFilter(value); setVisibleCount(12); }}
                    className={`px-3 py-2 rounded-lg text-xs font-bold transition-colors ${
                      resultFilter === value ? "bg-[#81b64c] text-white" : "text-[#aaa79f] hover:text-white"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <input
                value={search}
                onChange={(event) => { setSearch(event.target.value); setVisibleCount(12); }}
                placeholder="Search opponent"
                className="lg:max-w-xs flex-1 rounded-xl border border-[#363430] bg-[#262522] px-3.5 py-2.5 text-sm text-white outline-none focus:border-[#81b64c]"
              />
              {timeClasses.length > 0 && (
                <select
                  value={timeFilter}
                  onChange={(event) => { setTimeFilter(event.target.value); setVisibleCount(12); }}
                  className="rounded-xl border border-[#363430] bg-[#262522] px-3.5 py-2.5 text-sm text-white outline-none"
                >
                  <option value="all">All time controls</option>
                  {timeClasses.map((time) => <option key={time} value={time}>{time}</option>)}
                </select>
              )}
            </div>

            {filteredGames.length === 0 ? (
              <div className="rounded-2xl border border-[#363430] bg-[#262522] p-10 text-center text-sm text-[#aaa79f]">
                {games.length === 0 ? "No recent games were available to retrieve." : "No games match these filters."}
              </div>
            ) : (
              <>
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
                  {filteredGames.slice(0, visibleCount).map((game) => {
                    const playerIsWhite = game.player_color
                      ? game.player_color === "white"
                      : game.white?.username?.toLowerCase() === username.toLowerCase();
                    const opponent = playerIsWhite ? (game.black || { username: "", rating: null }) : (game.white || { username: "", rating: null });
                    const date = formatDate(game.end_time);
                    const result = game.player_result;
                    const resultLabel = result === "unknown"
                      ? "Unknown"
                      : result.charAt(0).toUpperCase() + result.slice(1);
                    const resultClass = result === "win"
                      ? "text-[#81b64c]"
                      : result === "loss"
                        ? "text-[#ed7a69]"
                        : "text-[#c3c0b9]";
                    const analysisStatus = analysisStatuses[game.uuid];
                    const statusLabel = analysisStatus === "completed"
                      ? "Analyzed"
                      : analysisStatus === "analyzing"
                        ? "Analyzing"
                        : analysisStatus === "failed"
                          ? "Analysis failed"
                          : "Not analyzed";
                    const statusClass = analysisStatus === "completed"
                      ? "border-[#81b64c]/40 bg-[#81b64c]/10 text-[#9bd15d]"
                      : analysisStatus === "analyzing"
                        ? "border-sky-400/30 bg-sky-400/10 text-sky-300"
                        : analysisStatus === "failed"
                          ? "border-red-500/30 bg-red-500/10 text-red-300"
                          : "border-[#484541] bg-[#1b1a17] text-[#aaa79f]";

                    return (
                      <button
                        key={game.uuid}
                        type="button"
                        onClick={() => openGame(game)}
                        className="text-left rounded-2xl border border-[#363430] bg-[#262522] p-3.5 hover:border-[#5f5b53] transition-colors"
                      >
                        <div className="flex gap-3">
                          <div className="w-[92px] sm:w-[108px] shrink-0">
                            <MiniBoard game={game} />
                          </div>
                          <div className="min-w-0 flex-1 py-0.5">
                            <div className="flex items-start justify-between gap-2">
                              <div className="min-w-0">
                                <p className="text-sm font-bold text-white truncate">{opponent.username || "Opponent unavailable"}</p>
                                {opponent.rating && <p className="text-xs text-[#9e9b94] mt-0.5">{opponent.rating}</p>}
                              </div>
                              <span className={`text-xs font-black ${resultClass}`}>{resultLabel}</span>
                            </div>
                            <p className="mt-3 text-xs text-[#aaa79f] truncate">
                              {game.opening_name || "Opening unavailable"}
                            </p>
                            <p className="mt-1 text-[11px] text-[#77746d]">
                              {[date, game.time_class, formatTimeControl(game.time_control), game.rated ? "Rated" : null].filter(Boolean).join(" · ") || "Details unavailable"}
                            </p>
                            <span className={`inline-flex mt-2 rounded-md border px-2 py-1 text-[10px] font-bold ${statusClass}`}>
                              {statusLabel}
                            </span>
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>
                {visibleCount < filteredGames.length && (
                  <button
                    type="button"
                    onClick={() => setVisibleCount((count) => count + 12)}
                    className="mx-auto px-5 py-2.5 rounded-xl border border-[#484541] text-sm font-bold text-[#d1cec7] hover:bg-[#262522]"
                  >
                    Load more
                  </button>
                )}
              </>
            )}
          </>
        )}
      </div>
    </NavigationShell>
  );
}
