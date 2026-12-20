"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Chess } from "chess.js";
import NavigationShell from "@/components/NavigationShell";
import { useChessCom } from "@/lib/ChessComContext";
import { getChessComGame, type ChessComGame } from "@/lib/api";
import { getLatestAnalysis, subscribeAnalysisStatus, type StoredAnalysisStatus } from "@/lib/analysisStorage";
import { SVG_PIECES, type PieceCode } from "@/lib/pieces/ChessPieceSvg";
import { BOTS } from "@/lib/bots/botConfig";
import { botGameToChessComGame, loadBotGames, type BotGameRecord } from "@/lib/bots/botStorage";
import "./game-library.css";

const MiniBoard = React.memo(function MiniBoard({ game, flipped }: { game: ChessComGame; flipped: boolean }) {
  const board = useMemo(() => {
    try {
      const chess = new Chess(game.fen || undefined);
      if (!game.fen) {
        if (!game.pgn) return null;
        chess.loadPgn(game.pgn);
      }
      const squares = chess.board().flat();
      return flipped ? squares.reverse() : squares;
    } catch {
      return null;
    }
  }, [game.fen, game.pgn, flipped]);

  if (!board) return <div className="library-board grid place-items-center text-xs text-[#b3b5a9]">Preview unavailable</div>;
  return (
    <div className="library-board" role="img" aria-label={`Final position, ${flipped ? "black" : "white"} at bottom`}>
      {board.map((piece, index) => {
        const light = (Math.floor(index / 8) + index % 8) % 2 === 0;
        const Piece = piece ? SVG_PIECES[`${piece.color}${piece.type}` as PieceCode] : null;
        return (
          <div key={index} className={`library-square ${light ? "light" : "dark"}`}>
            {Piece && <Piece className="block w-full h-full object-contain" />}
          </div>
        );
      })}
    </div>
  );
});

function formatTimeControl(control?: string | null) {
  if (!control) return "";
  if (control.includes("/")) {
    const [moves, seconds] = control.split("/").map(Number);
    return moves > 0 && seconds > 0 ? `${seconds / 86400}d / move` : control;
  }
  const [base, increment = 0] = control.split("+").map(Number);
  if (!Number.isFinite(base) || !Number.isFinite(increment)) return control;
  const duration = base % 60 === 0 ? `${base / 60} min` : `${base} sec`;
  return increment ? `${duration} + ${increment}s` : duration;
}

const MONTHS = Array.from({ length: 12 }, (_, i) =>
  new Date(2024, i, 1).toLocaleString(undefined, { month: "short" })
);

function MonthPicker({ year, month, joined, disabled, onSelect }: {
  year: number; month: number; joined?: number | null; disabled: boolean;
  onSelect: (year: number, month: number) => void;
}) {
  const now = new Date();
  const first = joined ? new Date(joined * 1000) : new Date(2005, 0, 1);
  const [open, setOpen] = useState(false);
  const [browsingYear, setBrowsingYear] = useState(year);
  const ref = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => {
      if (!ref.current?.contains(event.target as Node)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        trigger.current?.focus();
      }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);
  return (
    <div ref={ref} className="relative">
      <button ref={trigger} type="button" disabled={disabled} aria-expanded={open}
        onClick={() => { setBrowsingYear(year); setOpen(!open); }}
        className="library-control flex items-center gap-2 whitespace-nowrap">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
          <rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v5m10-5v5M3 10h18"/>
        </svg>
        {new Date(year, month - 1, 1).toLocaleDateString(undefined, { month: "long", year: "numeric" })}
        <span aria-hidden="true">⌄</span>
      </button>
      {open && <div className="library-calendar" aria-label="Choose archive month">
        <div className="flex items-center justify-between gap-2 mb-3">
          <button type="button" aria-label="Previous year" disabled={browsingYear <= first.getFullYear()}
            onClick={() => setBrowsingYear(y => y - 1)} className="library-calendar-arrow">‹</button>
          <select aria-label="Archive year" value={browsingYear} onChange={e => setBrowsingYear(Number(e.target.value))}
            className="bg-transparent text-white font-semibold outline-none text-center">
            {Array.from({ length: now.getFullYear() - first.getFullYear() + 1 }, (_, i) => now.getFullYear() - i).map(y =>
              <option className="bg-[#242720]" value={y} key={y}>{y}</option>
            )}
          </select>
          <button type="button" aria-label="Next year" disabled={browsingYear >= now.getFullYear()}
            onClick={() => setBrowsingYear(y => y + 1)} className="library-calendar-arrow">›</button>
        </div>
        <div className="grid grid-cols-3 gap-1.5">
          {MONTHS.map((label, i) => {
            const selected = year === browsingYear && month === i + 1;
            const unavailable = (browsingYear === now.getFullYear() && i > now.getMonth()) ||
              (browsingYear === first.getFullYear() && i < first.getMonth());
            return <button key={label} type="button" aria-pressed={selected} disabled={unavailable}
              className={`library-month ${selected ? "selected" : ""}`}
              onClick={() => { setOpen(false); trigger.current?.focus(); onSelect(browsingYear, i + 1); }}>{label}</button>;
          })}
        </div>
      </div>}
    </div>
  );
}

function GameCard({ game, username, status, onOpen }: {
  game: ChessComGame; username: string; status?: StoredAnalysisStatus; onOpen: () => void;
}) {
  const white = game.player_color ? game.player_color === "white" : game.white.username.toLowerCase() === username.toLowerCase();
  const own = white ? game.white : game.black;
  const opponent = white ? game.black : game.white;
  const result = game.player_result;
  const score = result === "draw" || game.result === "1/2-1/2" ? "½–½"
    : game.result === "1-0" || game.result === "0-1" ? game.result.replace("-", "–")
    : result === "win" || result === "loss" ? (white === (result === "win") ? "1–0" : "0–1") : "—";
  const date = game.end_time ? new Date(game.end_time * 1000) : null;
  const action = status === "completed" ? "Reviewed" : status === "analyzing" ? "Analyzing…" : status === "failed" ? "Retry analysis" : "Review game";
  return (
    <button type="button" onClick={onOpen} className="library-card">
      <div className="library-card-board"><MiniBoard game={game} flipped={!white} /></div>
      <div className="library-card-content">
        <div className="flex items-center justify-between gap-2">
          <span className="text-sm font-medium text-[#b9bdaf] capitalize">
            {[game.time_class, formatTimeControl(game.time_control)].filter(Boolean).join(" · ")}
          </span>
          <span className={`library-result ${result}`}>{result}</span>
        </div>
        <div className="library-players">
          {[{ player: own, white }, { player: opponent, white: !white }].map(({ player, white }, i) => (
            <div key={i} className="flex items-center gap-2 min-w-0">
              <span className={`library-color ${white ? "white" : "black"}`} aria-label={white ? "White" : "Black"} />
              <span className="truncate font-semibold text-[#f0f1e9]">{player.username}</span>
              <span className="ml-auto text-xs text-[#afb2a6] tabular-nums">{player.rating ?? "—"}</span>
            </div>
          ))}
        </div>
        <div className="library-opening">
          <p className="text-sm leading-snug font-medium text-[#e2e4d8] line-clamp-2" title={game.opening_name || undefined}>
            {game.opening_name || "Opening unavailable"}
          </p>
          <p className="mt-1 text-xs text-[#a7ab9e]">{[game.eco, game.rated ? "Rated" : "Unrated", score + " (W–B)"].filter(Boolean).join(" · ")}</p>
        </div>
        <div className="library-card-footer">
          <span className="text-xs text-[#aeb1a3]">
            {date ? date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) + " · " +
              date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }) : "Date unavailable"}
          </span>
          <span className="text-xs font-semibold text-[#b9dd95]">{action} <span aria-hidden="true">↗</span></span>
        </div>
      </div>
    </button>
  );
}

export default function HomePage() {
  const router = useRouter();
  const { profile, username, games, isRestoring, isSyncing, error, selectedYear, selectedMonth, sync } = useChessCom();
  const [sourceFilter, setSourceFilter] = useState<"chesscom" | "bots">("chesscom");
  const [botFilter, setBotFilter] = useState<string>("all");
  const [botGames, setBotGames] = useState<BotGameRecord[]>([]);
  const [resultFilter, setResultFilter] = useState("all");
  const [timeFilter, setTimeFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [visibleCount, setVisibleCount] = useState(12);
  const [analysisStatuses, setAnalysisStatuses] = useState<Record<string, StoredAnalysisStatus>>({});
  const [openError, setOpenError] = useState<string | null>(null);
  const openingGamesRef = useRef(new Set<string>());
  const now = new Date();
  const year = selectedYear ?? now.getFullYear();
  const month = selectedMonth ?? now.getMonth() + 1;

  useEffect(() => {
    setBotGames(loadBotGames());
  }, []);

  useEffect(() => {
    if (!isRestoring && (!profile || !username) && botGames.length > 0) {
      setSourceFilter("bots");
    }
  }, [isRestoring, profile, username, botGames.length]);

  const activeBotMode = sourceFilter === "bots" || !profile || !username;

  const filteredGames = useMemo(() => games.filter(game => {
    if (resultFilter !== "all" && game.player_result !== resultFilter) return false;
    if (timeFilter !== "all" && game.time_class !== timeFilter) return false;
    const opponent = game.white.username.toLowerCase() === username?.toLowerCase() ? game.black.username : game.white.username;
    return opponent.toLowerCase().includes(search.trim().toLowerCase());
  }), [games, resultFilter, timeFilter, search, username]);

  const filteredBotGames = useMemo(() => botGames.filter(game => {
    if (resultFilter !== "all" && game.playerResult !== resultFilter) return false;
    if (botFilter !== "all" && game.botId !== botFilter) return false;
    return true;
  }), [botGames, resultFilter, botFilter]);

  const activeStatsSource = activeBotMode
    ? botGames.map(g => ({ player_result: g.playerResult }))
    : games;
  const stats = useMemo(() => ({
    wins: activeStatsSource.filter(g => g.player_result === "win").length,
    losses: activeStatsSource.filter(g => g.player_result === "loss").length,
    draws: activeStatsSource.filter(g => g.player_result === "draw").length,
  }), [activeStatsSource]);
  const timeClasses = Array.from(new Set(games.map(g => g.time_class).filter(Boolean))) as string[];

  useEffect(() => {
    let cancelled = false;
    const ids = [...games.map(g => g.uuid), ...botGames.map(g => g.id)];
    if (ids.length === 0) return;
    void Promise.all(ids.map(async uuid => [uuid, await getLatestAnalysis(uuid)] as const)).then(entries => {
      if (!cancelled) setAnalysisStatuses(Object.fromEntries(entries.filter(([, record]) => record?.status).map(([uuid, record]) => [uuid, record!.status])));
    });
    return () => { cancelled = true; };
  }, [games, botGames]);
  useEffect(() => subscribeAnalysisStatus((uuid, status) => setAnalysisStatuses(current => ({ ...current, [uuid]: status }))), []);

  function openBotGame(record: BotGameRecord) {
    const whiteIsPlayer = record.playerColor === "white";
    sessionStorage.setItem("analysis_meta", JSON.stringify({
      pgn: record.pgn,
      gameId: record.id,
      chessComGameUuid: record.id,
      isBotGame: true,
      useLlm: true,
      userProvider: "gemini",
      isFast: true,
      white: {
        username: whiteIsPlayer ? record.playerName : `${record.botName} (Bot)`,
        rating: whiteIsPlayer ? undefined : record.botRating,
        avatar: whiteIsPlayer ? profile?.avatar : `/bots/${record.botName}.png`,
      },
      black: {
        username: whiteIsPlayer ? `${record.botName} (Bot)` : record.playerName,
        rating: whiteIsPlayer ? record.botRating : undefined,
        avatar: whiteIsPlayer ? `/bots/${record.botName}.png` : profile?.avatar,
      },
    }));
    sessionStorage.removeItem("current_game_analysis");
    router.push(`/analyse/${encodeURIComponent(record.id)}`);
  }

  async function openGame(game: ChessComGame) {
    if (openingGamesRef.current.has(game.uuid)) return;
    openingGamesRef.current.add(game.uuid);
    setOpenError(null);
    try {
      const pgn = game.pgn || (await getChessComGame(game.uuid)).pgn;
      if (!pgn) throw new Error("Game moves are unavailable. Sync the archive and try again.");
      sessionStorage.setItem("analysis_meta", JSON.stringify({
        pgn, useLlm: true, userProvider: "gemini", isFast: true,
        chessComGameUuid: game.uuid, gameId: game.uuid, white: game.white, black: game.black,
        openingName: game.opening_name, openingEco: game.eco,
      }));
      sessionStorage.removeItem("current_game_analysis");
      router.push(`/analyse/${encodeURIComponent(game.uuid)}`);
    } catch (err) {
      setOpenError(err instanceof Error ? err.message : "Could not open this game.");
    } finally {
      openingGamesRef.current.delete(game.uuid);
    }
  }

  return (
    <NavigationShell>
      <div className="library-page w-full max-w-[1600px] mx-auto p-4 sm:p-6 lg:p-8 flex flex-col gap-6">
        {isRestoring ? <div className="library-empty animate-pulse">Loading game library…</div> : (!profile || !username) && botGames.length === 0 ? (
          <div className="min-h-[70vh] grid place-items-center">
            <div className="library-empty max-w-xl">
              <h1 className="text-3xl font-bold text-white">Build your game library</h1>
              <p className="my-5 text-sm">Connect a public Chess.com username to retrieve games and review your play in Chesslysis, or challenge our built-in bots.</p>
              <div className="flex flex-wrap items-center justify-center gap-3">
                <Link href="/profile" className="library-sync inline-flex">Connect Chess.com profile</Link>
                <Link href="/play" className="library-control inline-flex font-semibold">Play vs Bots</Link>
              </div>
              <p className="mt-5 text-xs">Chesslysis is independent and is not affiliated with Chess.com.</p>
            </div>
          </div>
        ) : <>
          <header className="library-header">
            <div>
              <p className="flex items-center gap-2 text-sm font-medium text-[#b7b9ad]">
                <span className="h-2 w-2 rounded-full bg-[#a5d477]" />
                {activeBotMode ? "Bot Arena · Local History" : `${username} · Chess.com`}
              </p>
              <h1 className="mt-2 text-3xl sm:text-4xl font-bold tracking-tight text-[#f5f5ee]">Game library</h1>
            </div>
            <div className="flex items-center flex-wrap gap-2">
              <Link href="/play" className="library-control flex items-center gap-2 font-semibold">
                Play vs Bots
              </Link>
              {!activeBotMode && profile && (
                <>
                  <MonthPicker year={year} month={month} joined={profile.joined} disabled={isSyncing}
                    onSelect={(y, m) => { setVisibleCount(12); setTimeFilter("all"); void sync(y, m); }} />
                  <button type="button" onClick={() => void sync(year, month)} disabled={isSyncing} className="library-sync flex items-center gap-2">
                    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M20 7v5h-5M4 17v-5h5M5 8a8 8 0 0 1 13-3l2 3M4 16l2 3a8 8 0 0 0 13-3"/></svg>
                    {isSyncing ? "Syncing…" : "Sync games"}
                  </button>
                </>
              )}
              {(!profile || !username) && (
                <Link href="/profile" className="library-sync inline-flex">Connect Chess.com</Link>
              )}
            </div>
          </header>
          {(error || openError) && <div role="alert" className="rounded-xl border border-red-500/30 bg-red-950/30 px-4 py-3 text-sm text-red-200">{openError || error}</div>}
          <section className="library-stats grid grid-cols-2 lg:grid-cols-4" aria-label={activeBotMode ? "Bot game statistics" : "Monthly game statistics"}>
            {[
              ["Games played", activeBotMode ? botGames.length : games.length, "text-[#f3f3eb]"],
              ["Wins", stats.wins, "text-[#b2e18a]"],
              ["Losses", stats.losses, "text-[#f3a59a]"],
              ["Draws", stats.draws, "text-[#d5d4c9]"],
            ].map(([label, value, color]) => (
              <div key={label} className="library-stat">
                <p className="text-sm text-[#acafa1]">{label}</p>
                <p className={`mt-1 text-3xl font-semibold tracking-tight tabular-nums ${color}`}>{value}</p>
                {label === "Wins" && stats.wins + stats.losses + stats.draws > 0 && <span className="text-xs text-[#adb3a1]">{Math.round(100 * stats.wins / (stats.wins + stats.losses + stats.draws))}% win rate</span>}
              </div>
            ))}
          </section>
          <div className="flex flex-wrap gap-3 items-stretch sm:items-center">
            {profile && username && (
              <div className="flex items-center gap-1 p-1 rounded-xl bg-[#22241f] border border-[#373a31] w-fit" role="group" aria-label="Game source">
                <button type="button" aria-pressed={!activeBotMode}
                  onClick={() => { setSourceFilter("chesscom"); setVisibleCount(12); }}
                  className={`px-3 py-2 rounded-lg text-xs font-semibold ${!activeBotMode ? "bg-[#b1dc8a] text-[#182016]" : "text-[#b9bdaf] hover:text-white"}`}>
                  Chess.com ({games.length})
                </button>
                <button type="button" aria-pressed={activeBotMode}
                  onClick={() => { setSourceFilter("bots"); setVisibleCount(12); }}
                  className={`px-3 py-2 rounded-lg text-xs font-semibold ${activeBotMode ? "bg-[#b1dc8a] text-[#182016]" : "text-[#b9bdaf] hover:text-white"}`}>
                  Bot Games ({botGames.length})
                </button>
              </div>
            )}
            <div className="flex items-center gap-1 p-1 rounded-xl bg-[#22241f] border border-[#373a31] w-fit">
              {["all", "win", "loss", "draw"].map((value, i) => <button key={value} type="button" aria-pressed={resultFilter === value}
                onClick={() => { setResultFilter(value); setVisibleCount(12); }}
                className={`px-3 py-2 rounded-lg text-xs font-semibold ${resultFilter === value ? "bg-[#b1dc8a] text-[#182016]" : "text-[#b9bdaf] hover:text-white"}`}>{["All", "Wins", "Losses", "Draws"][i]}</button>)}
            </div>
            {activeBotMode ? (
              <select value={botFilter} onChange={e => { setBotFilter(e.target.value); setVisibleCount(12); }} aria-label="Filter bot opponent" className="library-control">
                <option value="all">All bots</option>
                {BOTS.map(bot => <option key={bot.id} value={bot.id}>{bot.name} ({bot.rating} · {bot.tier})</option>)}
              </select>
            ) : (
              <>
                <input value={search} onChange={e => { setSearch(e.target.value); setVisibleCount(12); }} placeholder="Search opponent" aria-label="Search opponent" className="library-control flex-1 min-w-[160px]" />
                {timeClasses.length > 0 && <select value={timeFilter} onChange={e => { setTimeFilter(e.target.value); setVisibleCount(12); }} aria-label="Filter time class" className="library-control capitalize">
                  <option value="all">All formats</option>
                  {timeClasses.map(time => <option key={time} value={time}>{time}</option>)}
                </select>}
              </>
            )}
          </div>
          {activeBotMode ? (
            <>
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-lg font-semibold text-[#f2f3ea]">Bot Games</h2>
                <p className="text-xs text-[#aeb1a4]" aria-live="polite">{`Showing ${Math.min(visibleCount, filteredBotGames.length)} of ${filteredBotGames.length} games`}</p>
              </div>
              {filteredBotGames.length === 0 ? <div className="library-empty">{botGames.length === 0 ? "No bot games played yet. Click Play vs Bots to start a match!" : "No bot games match these filters."}</div> : <>
                <div className="library-grid">
                  {filteredBotGames.slice(0, visibleCount).map(record => (
                    <GameCard
                      key={record.id}
                      game={botGameToChessComGame(record)}
                      username={record.playerName}
                      status={analysisStatuses[record.id]}
                      onOpen={() => openBotGame(record)}
                    />
                  ))}
                </div>
                {visibleCount < filteredBotGames.length && <button type="button" onClick={() => setVisibleCount(count => count + 12)} className="library-control mx-auto font-semibold">Load more games · {filteredBotGames.length - visibleCount} remaining</button>}
              </>}
            </>
          ) : (
            <>
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-lg font-semibold text-[#f2f3ea]">Games</h2>
                <p className="text-xs text-[#aeb1a4]" aria-live="polite">{isSyncing ? "Loading archive…" : `Showing ${Math.min(visibleCount, filteredGames.length)} of ${filteredGames.length} games`}</p>
              </div>
              {filteredGames.length === 0 ? <div className="library-empty">{isSyncing ? "Loading your games…" : games.length === 0 ? "No games in this month." : "No games match these filters."}</div> : <>
                <div className="library-grid">
                  {filteredGames.slice(0, visibleCount).map(game => <GameCard key={game.uuid} game={game} username={username || ""} status={analysisStatuses[game.uuid]} onOpen={() => void openGame(game)} />)}
                </div>
                {visibleCount < filteredGames.length && <button type="button" onClick={() => setVisibleCount(count => count + 12)} className="library-control mx-auto font-semibold">Load more games · {filteredGames.length - visibleCount} remaining</button>}
              </>}
            </>
          )}
        </>}
      </div>
    </NavigationShell>
  );
}
