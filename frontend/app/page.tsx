"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import NavigationShell from "@/components/NavigationShell";
import BotAvatar from "@/components/BotAvatar";
import LearningStreakCard from "@/components/LearningStreakCard";
import { MiniBoard } from "@/components/MiniBoard";
import { useChessCom } from "@/lib/ChessComContext";
import { SVG_PIECES } from "@/lib/pieces/ChessPieceSvg";
import { BOTS } from "@/lib/bots/botConfig";
import { loadBotGames, type BotGameRecord } from "@/lib/bots/botStorage";
import { mergeUnifiedGames, openUnifiedGame, type UnifiedGame } from "@/lib/history/unifiedGames";
import { buildRepertoireSummary } from "@/lib/repertoire/openingStats";
import {
  fetchDailyPuzzle,
  formatPuzzleTheme,
  loadPuzzleProgress,
  reconstructDailyPuzzle,
  type PuzzleProgress,
  type ReconstructedPuzzle,
} from "@/lib/puzzles/dailyPuzzle";
import { getLearningStreakSummary, subscribeStreakUpdates } from "@/lib/streak/learningStreak";
import { getFallbackAvatarUrl } from "@/lib/avatars";
import { getLatestAnalysis, subscribeAnalysisStatus, type StoredAnalysisStatus } from "@/lib/analysisStorage";
import "./game-library.css";

interface QuickStatGroup {
  games: number;
  wins: number;
  draws: number;
  losses: number;
  winRate: number | null;
}

function summarizeRecord(items: Array<{ result: "win" | "loss" | "draw" | "unknown" }>): QuickStatGroup {
  let wins = 0;
  let draws = 0;
  let losses = 0;
  for (const item of items) {
    if (item.result === "win") wins++;
    else if (item.result === "draw") draws++;
    else if (item.result === "loss") losses++;
  }
  const decided = wins + draws + losses;
  return {
    games: items.length,
    wins,
    draws,
    losses,
    winRate: decided > 0 ? Math.round((wins / decided) * 100) : null,
  };
}

function QuickStatPanel({ title, subtitle, stats }: { title: string; subtitle: string; stats: QuickStatGroup }) {
  const total = stats.wins + stats.draws + stats.losses;
  const winPct = total ? (stats.wins / total) * 100 : 0;
  const drawPct = total ? (stats.draws / total) * 100 : 0;
  const lossPct = total ? (stats.losses / total) * 100 : 0;

  return (
    <div className="rounded-2xl border border-[#363430] bg-[#262522] p-4 flex flex-col gap-3">
      <div className="flex items-baseline justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-white">{title}</h3>
          <p className="text-[11px] text-[#9e9b94]">{subtitle}</p>
        </div>
        <span className="text-lg font-extrabold text-[#a5ce76] tabular-nums">
          {stats.winRate !== null ? `${stats.winRate}%` : "—"}
        </span>
      </div>

      <div className="flex h-2.5 overflow-hidden rounded-full bg-[#1b1a17]" aria-label={`${title} outcome distribution`}>
        {total > 0 && (
          <>
            <div style={{ width: `${winPct}%` }} className="bg-[#81b64c]" title={`Wins: ${stats.wins}`} />
            <div style={{ width: `${drawPct}%` }} className="bg-[#9e9b94]" title={`Draws: ${stats.draws}`} />
            <div style={{ width: `${lossPct}%` }} className="bg-[#e07871]" title={`Losses: ${stats.losses}`} />
          </>
        )}
      </div>

      <div className="grid grid-cols-4 gap-2 text-xs tabular-nums">
        <div>
          <span className="text-[#9e9b94] block text-[10px]">Games</span>
          <span className="font-bold text-white">{stats.games}</span>
        </div>
        <div>
          <span className="text-[#9e9b94] block text-[10px]">Wins</span>
          <span className="font-bold text-[#a5ce76]">{stats.wins}</span>
        </div>
        <div>
          <span className="text-[#9e9b94] block text-[10px]">Draws</span>
          <span className="font-bold text-[#d1cec7]">{stats.draws}</span>
        </div>
        <div>
          <span className="text-[#9e9b94] block text-[10px]">Losses</span>
          <span className="font-bold text-[#e07871]">{stats.losses}</span>
        </div>
      </div>
    </div>
  );
}

export default function HomePage() {
  const router = useRouter();
  const { profile, username, games: chessComGames } = useChessCom();

  const [botGames, setBotGames] = useState<BotGameRecord[]>([]);
  const [dailyPuzzle, setDailyPuzzle] = useState<ReconstructedPuzzle | null>(null);
  const [puzzleProgress, setPuzzleProgress] = useState<PuzzleProgress | null>(null);
  const [puzzleLoading, setPuzzleLoading] = useState(true);
  const [puzzleError, setPuzzleError] = useState(false);

  const [analysisStatuses, setAnalysisStatuses] = useState<Record<string, StoredAnalysisStatus>>({});
  const [openError, setOpenError] = useState<string | null>(null);
  const [currentStreak, setCurrentStreak] = useState<number>(0);
  const openingGamesRef = useRef(new Set<string>());

  useEffect(() => {
    const id = requestAnimationFrame(() => setBotGames(loadBotGames()));
    return () => cancelAnimationFrame(id);
  }, []);

  useEffect(() => {
    let cancelled = false;
    const refresh = () => {
      void getLearningStreakSummary(username).then((s) => {
        if (!cancelled) setCurrentStreak(s.currentStreak);
      });
    };
    refresh();
    const unsub = subscribeStreakUpdates(() => refresh());
    return () => {
      cancelled = true;
      unsub();
    };
  }, [username]);

  useEffect(() => {
    let cancelled = false;
    void fetchDailyPuzzle(false)
      .then((data) => {
        if (cancelled) return;
        const reconstructed = reconstructDailyPuzzle(data);
        setDailyPuzzle(reconstructed);
        setPuzzleProgress(loadPuzzleProgress(reconstructed.id, username));
        setPuzzleError(false);
      })
      .catch(() => {
        if (!cancelled) setPuzzleError(true);
      })
      .finally(() => {
        if (!cancelled) setPuzzleLoading(false);
      });
    return () => { cancelled = true; };
  }, [username]);

  const unifiedGames = useMemo(
    () => mergeUnifiedGames(chessComGames, botGames, username),
    [chessComGames, botGames, username]
  );

  const recentGames = useMemo(() => unifiedGames.slice(0, 4), [unifiedGames]);

  useEffect(() => {
    let cancelled = false;
    if (recentGames.length === 0) return;
    void Promise.all(recentGames.map(async (g) => [g.sourceId, await getLatestAnalysis(g.sourceId)] as const)).then((entries) => {
      if (!cancelled) {
        setAnalysisStatuses(Object.fromEntries(entries.filter(([, r]) => r?.status).map(([id, r]) => [id, r!.status])));
      }
    });
    return () => { cancelled = true; };
  }, [recentGames]);

  useEffect(() => subscribeAnalysisStatus((uuid, status) => setAnalysisStatuses((curr) => ({ ...curr, [uuid]: status }))), []);

  const chessComStats = useMemo(
    () => summarizeRecord(chessComGames.map((g) => ({ result: g.player_result }))),
    [chessComGames]
  );
  const botStats = useMemo(
    () => summarizeRecord(botGames.map((g) => ({ result: g.playerResult }))),
    [botGames]
  );

  const repertoireSummary = useMemo(() => buildRepertoireSummary(unifiedGames), [unifiedGames]);

  const handleOpenGame = async (game: UnifiedGame) => {
    if (openingGamesRef.current.has(game.uid)) return;
    openingGamesRef.current.add(game.uid);
    setOpenError(null);
    try {
      await openUnifiedGame(game, router, profile?.avatar);
    } catch (err) {
      setOpenError(err instanceof Error ? err.message : "Could not open this game.");
    } finally {
      openingGamesRef.current.delete(game.uid);
    }
  };

  const WhiteKing = SVG_PIECES.wk;
  const streakColors =
    currentStreak >= 14
      ? { text: "text-[#fca5a5]", flame: "#ef4444", inner: "#fde047" }
      : currentStreak >= 7
        ? { text: "text-[#fdba74]", flame: "#f97316", inner: "#fef08a" }
        : currentStreak >= 3
          ? { text: "text-[#fcd34d]", flame: "#f59e0b", inner: "#fef9c3" }
          : { text: "text-[#93c5fd]", flame: "#3b82f6", inner: "#bae6fd" };

  return (
    <NavigationShell>
      <div className="w-full max-w-[1380px] mx-auto p-3 sm:p-5 lg:p-6 flex flex-col gap-5">
        {/* Compact Header */}
        <header className="flex items-center justify-between gap-3 rounded-2xl border border-[#363430] bg-[#1b1a17] px-4 py-3">
          <div className="flex items-center gap-3 min-w-0">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/icon.png" alt="Chesslysis" className="size-9 rounded-xl object-contain shrink-0" />
            <span className="font-extrabold text-base sm:text-lg text-white tracking-tight">Chesslysis</span>
          </div>
          <div className="flex items-center gap-3.5 shrink-0">
            <Link
              href="/profile#streak"
              title={`Learning streak: ${currentStreak} ${currentStreak === 1 ? "day" : "days"}`}
              aria-label={`Learning streak ${currentStreak} days`}
              className={`flex items-center gap-1 text-sm font-extrabold tabular-nums transition-opacity hover:opacity-85 ${streakColors.text}`}
            >
              <svg className="size-5 shrink-0 animate-flame" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M12.5 2C12.5 2 18 6.8 18 12.6C18 16.5 15.2 20 12 20C8.8 20 6 16.8 6 13.2C6 10.1 7.8 7.5 9.2 6.1C9.2 6.1 8.9 8.7 10.5 9.8C10.5 9.8 10.1 5.8 12.5 2Z"
                  fill={streakColors.flame}
                />
                <path
                  d="M12.1 11.4C12.1 11.4 14.5 13.3 14.5 15.6C14.5 17.3 13.4 18.6 12 18.6C10.6 18.6 9.5 17.3 9.5 15.6C9.5 14.1 10.6 12.6 12.1 11.4Z"
                  fill={streakColors.inner}
                />
              </svg>
              <span>{currentStreak}</span>
            </Link>
            <Link
              href="/profile"
              aria-label={username ? `Profile (${username})` : "Connect Chess.com profile"}
              title={username ? `Profile (${username})` : "Connect Chess.com profile"}
              className="shrink-0 rounded-full transition-opacity hover:opacity-85"
            >
              {username ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={profile?.avatar || getFallbackAvatarUrl(username)}
                  alt={username}
                  className="size-8 rounded-full object-cover"
                />
              ) : (
                <div className="size-8 rounded-full bg-[#262522] grid place-items-center">
                  <WhiteKing size={22} />
                </div>
              )}
            </Link>
          </div>
        </header>

        {/* Primary Actions: Play vs Bots + Daily Puzzle */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-4" aria-label="Primary actions">
          {/* Play vs Bots */}
          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-4 sm:p-5 flex flex-col justify-between gap-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base sm:text-lg font-bold text-white">Play vs Bots</h2>
                <p className="text-xs text-[#a8a6a2] mt-0.5">
                  Challenge Pippin (400) to Zerith (2400), then review every move.
                </p>
              </div>
              <Link
                href="/play"
                className="shrink-0 rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-4 py-2 text-xs font-extrabold text-white transition-colors"
              >
                Play
              </Link>
            </div>
            <div className="grid grid-cols-4 gap-2">
              {BOTS.map((bot) => (
                <Link
                  key={bot.id}
                  href={`/play?bot=${bot.id}`}
                  className="rounded-xl border border-[#363430] bg-[#1b1a17] hover:border-[#81b64c] p-2 flex flex-col items-center text-center gap-1.5 transition-colors group"
                >
                  <BotAvatar bot={bot} className="size-11 sm:size-12" />
                  <div className="min-w-0 w-full">
                    <div className="text-xs font-bold text-white group-hover:text-[#a5ce76] truncate">{bot.name}</div>
                    <div className="text-[10px] font-mono text-[#9e9b94]">{bot.rating}</div>
                  </div>
                </Link>
              ))}
            </div>
          </div>

          {/* Daily Puzzle */}
          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-4 sm:p-5 flex items-center gap-4">
            <div className="w-28 sm:w-32 shrink-0 rounded-xl overflow-hidden border border-[#363430] bg-[#1b1a17]">
              {puzzleLoading ? (
                <div className="aspect-square animate-pulse bg-[#1b1a17]" />
              ) : dailyPuzzle ? (
                <MiniBoard fen={dailyPuzzle.initialFen} flipped={dailyPuzzle.playerColor === "black"} />
              ) : (
                <div className="aspect-square grid place-items-center p-2 text-center text-[11px] text-[#9e9b94]">
                  Puzzle offline
                </div>
              )}
            </div>
            <div className="min-w-0 flex-1 flex flex-col justify-between gap-2.5">
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <h2 className="text-base sm:text-lg font-bold text-white">Daily Puzzle</h2>
                  {dailyPuzzle && (
                    <span className="text-xs font-mono font-bold text-[#a5ce76] bg-[#1b1a17] border border-[#363430] px-2 py-0.5 rounded">
                      {dailyPuzzle.rating}
                    </span>
                  )}
                </div>
                <p className="text-xs text-[#a8a6a2] mt-1 line-clamp-2">
                  {puzzleError
                    ? "Could not reach Lichess right now."
                    : dailyPuzzle
                      ? `${dailyPuzzle.playerColor === "white" ? "White" : "Black"} to move · ${dailyPuzzle.themes.slice(0, 3).map(formatPuzzleTheme).join(", ")}`
                      : "Loading today's tactical challenge…"}
                </p>
                {puzzleProgress && puzzleProgress.status !== "unattempted" && (
                  <span className="inline-block mt-1.5 text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-[#81b64c]/15 text-[#a5ce76]">
                    {puzzleProgress.status}
                  </span>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Link
                  href="/puzzles"
                  className="rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-4 py-2 text-xs font-extrabold text-white transition-colors"
                >
                  {puzzleProgress?.status === "solved" ? "Review Puzzle" : "Solve Puzzle"}
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* Free Board Analysis & PGN Import Access */}
        <Link
          href="/analyse"
          className="rounded-2xl border border-[#363430] bg-[#262522] hover:border-[#81b64c] px-4 py-3.5 flex items-center justify-between gap-3 transition-colors group"
        >
          <div className="min-w-0">
            <h2 className="text-sm sm:text-base font-bold text-white group-hover:text-[#a5ce76]">Free Board Analysis</h2>
            <p className="text-xs text-[#a8a6a2] mt-0.5">
              Analyze any position with Stockfish, explore variations, or import a PGN.
            </p>
          </div>
          <span className="shrink-0 rounded-xl bg-[#1b1a17] border border-[#363430] group-hover:border-[#81b64c] px-3.5 py-2 text-xs font-extrabold text-[#a5ce76]">
            Open Board →
          </span>
        </Link>

        {/* Learning Progress: Streak + Opening Repertoire Preview */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-4" aria-label="Learning progress">
          <LearningStreakCard username={username} variant="compact" />

          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-4 flex flex-col justify-between gap-3">
            <div className="flex items-center justify-between gap-2">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-[#9e9b94]">Opening Repertoire</p>
                <p className="text-xs text-[#a8a6a2] mt-0.5">
                  Based on {repertoireSummary.totalAnalyzed} loaded {repertoireSummary.totalAnalyzed === 1 ? "game" : "games"}
                </p>
              </div>
              <Link href="/repertoire" className="text-xs font-bold text-[#81b64c] hover:text-[#a5ce76] shrink-0">
                Explore →
              </Link>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {[
                { label: "Top as White", item: repertoireSummary.white.mostFrequent },
                { label: "Top as Black", item: repertoireSummary.black.mostFrequent },
              ].map(({ label, item }) => (
                <div key={label} className="rounded-xl border border-[#363430] bg-[#1b1a17] p-2.5">
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-[#9e9b94]">{label}</span>
                  {item ? (
                    <>
                      <p className="text-xs font-bold text-white truncate mt-1" title={item.name}>
                        {item.eco ? `${item.eco} · ` : ""}{item.name}
                      </p>
                      <p className="text-[11px] text-[#a5ce76] mt-0.5 tabular-nums">
                        {item.winRate}% win · {item.games} {item.games === 1 ? "game" : "games"}
                      </p>
                    </>
                  ) : (
                    <p className="text-xs text-[#7d7a73] mt-1">No identified openings yet</p>
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Quick Analytics: Competitive Chess.com vs Bot Stats */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-4" aria-label="Quick analytics">
          <QuickStatPanel
            title="Chess.com Competitive"
            subtitle={username ? `Current archive (${chessComGames.length} games)` : "Connect Chess.com in Profile"}
            stats={chessComStats}
          />
          <QuickStatPanel
            title="Chesslysis Bots"
            subtitle="Local bot matches"
            stats={botStats}
          />
        </section>

        {/* Recent Games Feed (Latest 4 unified games) */}
        <section className="rounded-2xl border border-[#363430] bg-[#262522] p-4 sm:p-5 flex flex-col gap-3" aria-label="Recent games">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base sm:text-lg font-bold text-white">Recent Games</h2>
              <p className="text-xs text-[#9e9b94]">Latest Chess.com &amp; Bot matches</p>
            </div>
            <Link href="/history" className="text-xs font-bold text-[#81b64c] hover:text-[#a5ce76]">
              View All →
            </Link>
          </div>

          {openError && (
            <div role="alert" className="rounded-xl border border-red-500/30 bg-red-950/30 px-3 py-2 text-xs text-red-200">
              {openError}
            </div>
          )}

          {recentGames.length === 0 ? (
            <div className="rounded-xl border border-[#363430] bg-[#1b1a17] p-6 text-center text-xs text-[#9e9b94]">
              No recent games yet. Play a bot match or connect your Chess.com profile!
            </div>
          ) : (
            <div className="divide-y divide-[#363430] rounded-xl border border-[#363430] bg-[#1b1a17] overflow-hidden">
              {recentGames.map((game) => {
                const status = analysisStatuses[game.sourceId];
                const dateStr = game.playedAtMs
                  ? new Date(game.playedAtMs).toLocaleDateString(undefined, { month: "short", day: "numeric" })
                  : "—";
                return (
                  <button
                    key={game.uid}
                    type="button"
                    onClick={() => void handleOpenGame(game)}
                    className="w-full text-left px-3.5 py-3 hover:bg-[#262522] flex items-center justify-between gap-3 transition-colors"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className={`size-2.5 rounded-sm border border-[#918a7e] shrink-0 ${game.playerColor === "white" ? "bg-[#f5f2eb]" : "bg-[#171614]"}`} />
                        <span className="text-sm font-bold text-white truncate">
                          vs {game.opponentName}
                        </span>
                        {game.opponentRating && (
                          <span className="text-xs font-mono text-[#9e9b94] shrink-0">({game.opponentRating})</span>
                        )}
                        <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-[#262522] text-[#b9b6af] border border-[#363430] shrink-0">
                          {game.source === "bot" ? "Bot" : "Chess.com"}
                        </span>
                      </div>
                      <p className="text-xs text-[#9e9b94] mt-0.5 truncate">
                        {game.timeControlLabel} · {dateStr}
                        {game.openingName ? ` · ${game.openingName}` : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-2.5 shrink-0">
                      <span
                        className={`text-xs font-bold capitalize px-2 py-0.5 rounded ${
                          game.result === "win"
                            ? "bg-[#81b64c]/20 text-[#a5ce76]"
                            : game.result === "loss"
                              ? "bg-[#e07871]/20 text-[#e07871]"
                              : "bg-[#363430] text-[#d1cec7]"
                        }`}
                      >
                        {game.result}
                      </span>
                      <span className="text-xs font-semibold text-[#a5ce76]">
                        {status === "completed" ? "Reviewed" : "Review ↗"}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </NavigationShell>
  );
}
