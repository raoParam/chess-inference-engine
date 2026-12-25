"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import NavigationShell from "@/components/NavigationShell";
import BotAvatar from "@/components/BotAvatar";
import { MiniBoard } from "@/components/MiniBoard";
import QuickGuideModal, { hasSeenGuide } from "@/components/QuickGuideModal";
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
import { useUserAvatar } from "@/lib/avatars";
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
    <div className="rounded-xl sm:rounded-2xl bg-[#262522] sm:border sm:border-[#363430] p-3 sm:p-4 flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2">
        <div className="min-w-0">
          <h3 className="text-xs sm:text-sm font-bold text-white truncate">{title}</h3>
          <p className="text-[11px] text-[#9e9b94]">{subtitle}</p>
        </div>
        <span className="text-base sm:text-lg font-extrabold text-[#a5ce76] tabular-nums shrink-0">
          {stats.winRate !== null ? `${stats.winRate}%` : "—"}
        </span>
      </div>

      <div
        role="img"
        aria-label={`${title} outcomes: ${stats.wins} wins, ${stats.draws} draws, ${stats.losses} losses`}
        className="flex h-2 overflow-hidden rounded-full bg-[#1b1a17]"
      >
        {total > 0 && (
          <>
            <div style={{ width: `${winPct}%` }} className="bg-[#81b64c]" title={`Wins: ${stats.wins}`} />
            <div style={{ width: `${drawPct}%` }} className="bg-[#9e9b94]" title={`Draws: ${stats.draws}`} />
            <div style={{ width: `${lossPct}%` }} className="bg-[#e07871]" title={`Losses: ${stats.losses}`} />
          </>
        )}
      </div>

      <div className="flex items-center justify-between gap-2 text-[11px] sm:text-xs tabular-nums">
        <span className="text-[#9e9b94]"><strong className="text-white">{stats.games}</strong> G</span>
        <span className="text-[#9e9b94]"><strong className="text-[#a5ce76]">{stats.wins}</strong> W</span>
        <span className="text-[#9e9b94]"><strong className="text-[#d1cec7]">{stats.draws}</strong> D</span>
        <span className="text-[#9e9b94]"><strong className="text-[#e07871]">{stats.losses}</strong> L</span>
      </div>
    </div>
  );
}

export default function HomePage() {
  const router = useRouter();
  const { username, games: chessComGames } = useChessCom();

  const [botGames, setBotGames] = useState<BotGameRecord[]>([]);
  const [dailyPuzzle, setDailyPuzzle] = useState<ReconstructedPuzzle | null>(null);
  const [puzzleProgress, setPuzzleProgress] = useState<PuzzleProgress | null>(null);
  const [puzzleLoading, setPuzzleLoading] = useState(true);
  const [puzzleError, setPuzzleError] = useState(false);

  const [analysisStatuses, setAnalysisStatuses] = useState<Record<string, StoredAnalysisStatus>>({});
  const [openError, setOpenError] = useState<string | null>(null);
  const [currentStreak, setCurrentStreak] = useState<number>(0);
  const [guideOpen, setGuideOpen] = useState(false);
  const openingGamesRef = useRef(new Set<string>());

  useEffect(() => {
    const id = requestAnimationFrame(() => {
      if (!hasSeenGuide()) setGuideOpen(true);
    });
    return () => cancelAnimationFrame(id);
  }, []);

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
    () => summarizeRecord(unifiedGames.filter((g) => g.source === "chesscom").map((g) => ({ result: g.result }))),
    [unifiedGames]
  );
  const botStats = useMemo(
    () => summarizeRecord(unifiedGames.filter((g) => g.source === "bot").map((g) => ({ result: g.result }))),
    [unifiedGames]
  );

  const repertoireSummary = useMemo(() => buildRepertoireSummary(unifiedGames), [unifiedGames]);

  const handleOpenGame = async (game: UnifiedGame) => {
    if (openingGamesRef.current.has(game.uid)) return;
    openingGamesRef.current.add(game.uid);
    setOpenError(null);
    try {
      await openUnifiedGame(game, router);
    } catch (err) {
      setOpenError(err instanceof Error ? err.message : "Could not open this game.");
    } finally {
      openingGamesRef.current.delete(game.uid);
    }
  };

  const WhiteKing = SVG_PIECES.wk;
  const userAvatar = useUserAvatar(username || "guest");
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
      <div className="w-full max-w-[1380px] mx-auto px-3 py-2.5 sm:p-4 lg:p-5 flex flex-col gap-2.5 sm:gap-3.5">
        {/* Natural Borderless Header */}
        <header className="flex items-center justify-between md:justify-end gap-3 px-1 py-0.5">
          <div className="flex md:hidden items-center gap-2.5 min-w-0">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src="/icon.png" alt="Chesslysis logo" className="size-8 rounded-lg object-contain shrink-0" />
            <span className="font-extrabold text-base sm:text-lg text-white tracking-tight">Chesslysis</span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={() => setGuideOpen(true)}
              aria-label="Open quick guide"
              title="Quick guide & move legend"
              className="min-h-[44px] min-w-[44px] grid place-items-center rounded-xl text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
            >
              <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2} aria-hidden="true">
                <circle cx="12" cy="12" r="9.5" />
                <path strokeLinecap="round" strokeLinejoin="round" d="M9.5 9.25a2.5 2.5 0 1 1 3.7 2.2c-.8.45-1.2.95-1.2 1.8v.25" />
                <circle cx="12" cy="16.75" r="0.8" fill="currentColor" stroke="none" />
              </svg>
            </button>
            <Link
              href="/profile#streak"
              title={`Learning streak: ${currentStreak} ${currentStreak === 1 ? "day" : "days"}`}
              aria-label={`Learning streak ${currentStreak} days`}
              className={`min-h-[44px] min-w-[44px] px-2 flex items-center justify-center gap-1 rounded-xl text-sm font-extrabold tabular-nums transition-opacity hover:opacity-85 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${streakColors.text}`}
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
              className="shrink-0 min-h-[44px] min-w-[44px] grid place-items-center rounded-full transition-opacity hover:opacity-85 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
            >
              {userAvatar ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={userAvatar}
                  alt={username ? `${username} profile avatar` : "Chesslysis user avatar"}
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

        {/* Compact SEO Hero: Platform positioning & main capabilities */}
        <section className="px-1 pt-0.5 pb-1 flex flex-col gap-1.5" aria-label="About Chesslysis">
          <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-2">
            <div className="max-w-3xl">
              <h1 className="text-xl sm:text-2xl lg:text-[26px] font-extrabold tracking-tight text-white leading-tight">
                Free AI Chess Analysis &amp; Game Review
              </h1>
              <p className="mt-1 text-xs sm:text-sm text-[#b4b1a9] leading-relaxed">
                Chesslysis is a free chess analysis platform powered by Stockfish 19 WASM. Review Chess.com games, spot brilliant sacrifices and blunders, get plain-English AI coaching explanations, play bots, solve daily puzzles, and track your opening repertoire.
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <Link
                href="/analyse"
                className="min-h-[38px] inline-flex items-center rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-4 py-1.5 text-xs font-extrabold text-[#1d2817] transition-colors whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
              >
                Analyze a Game
              </Link>
              <Link
                href="/play"
                className="min-h-[38px] inline-flex items-center rounded-xl bg-[#262522] hover:bg-[#2f2d28] border border-[#363430] px-4 py-1.5 text-xs font-bold text-[#e0deda] transition-colors whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
              >
                Play Bots
              </Link>
            </div>
          </div>
        </section>

        {/* Primary Actions: Play vs Bots + Daily Puzzle */}
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-2.5 sm:gap-3" aria-label="Primary actions">
          {/* Play vs Bots */}
          <div className="rounded-2xl bg-[#262522] sm:border sm:border-[#363430] p-3.5 flex flex-col justify-between gap-2.5">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-base font-bold text-white">Play vs Bots</h2>
              <Link
                href="/play"
                className="shrink-0 min-h-[38px] inline-flex items-center rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-4 py-1.5 text-xs font-extrabold text-[#1d2817] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
              >
                Play
              </Link>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {BOTS.map((bot) => (
                <Link
                  key={bot.id}
                  href={`/play?bot=${bot.id}&autostart=1`}
                  className="rounded-xl bg-[#1b1a17] hover:bg-[#2f2d28] p-2 flex sm:flex-col items-center sm:text-center gap-2 sm:gap-1 transition-colors group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                >
                  <BotAvatar bot={bot} className="size-10 sm:size-12" />
                  <div className="min-w-0 flex-1 sm:w-full">
                    <div className="text-xs font-bold text-white group-hover:text-[#a5ce76] truncate">{bot.name}</div>
                    <div className="text-[11px] font-mono text-[#9e9b94]">{bot.rating}</div>
                  </div>
                </Link>
              ))}
            </div>
          </div>

          {/* Daily Puzzle (Chess.com / History-card inspired layout) */}
          <div className="rounded-2xl border border-[#373b30] bg-gradient-to-br from-[#242320] to-[#1a1916] hover:border-[#80976a]/70 transition-colors p-3.5 sm:p-4 flex flex-col min-[380px]:flex-row items-stretch gap-3.5 sm:gap-4 shadow-sm">
            <Link
              href="/puzzles"
              aria-label="Open daily puzzle"
              className="w-full max-w-[240px] mx-auto min-[380px]:mx-0 min-[380px]:w-[144px] sm:w-[168px] lg:w-[176px] shrink-0 rounded-xl overflow-hidden bg-[#1b1a17] ring-1 ring-[#3b3e34] hover:ring-[#81b64c] transition-all self-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
            >
              {puzzleLoading ? (
                <div className="aspect-square motion-safe:animate-pulse bg-[#1b1a17]" />
              ) : dailyPuzzle ? (
                <MiniBoard fen={dailyPuzzle.initialFen} flipped={dailyPuzzle.playerColor === "black"} />
              ) : (
                <div className="aspect-square grid place-items-center p-3 text-center text-xs text-[#9e9b94]">
                  Puzzle offline
                </div>
              )}
            </Link>
            <div className="min-w-0 flex-1 flex flex-col justify-between gap-3 py-0.5">
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-[#a5ce76]">
                    Daily Puzzle
                  </span>
                  {dailyPuzzle && (
                    <span className="text-xs font-mono font-bold text-[#f0f1e9] bg-[#161512] border border-[#373b30] px-2.5 py-0.5 rounded-md tabular-nums">
                      {dailyPuzzle.rating}
                    </span>
                  )}
                </div>
                <h2 className="text-base sm:text-lg font-extrabold text-white leading-snug">
                  {dailyPuzzle
                    ? `${dailyPuzzle.playerColor === "white" ? "White" : "Black"} to move`
                    : puzzleError
                      ? "Puzzle unavailable"
                      : "Loading puzzle…"}
                </h2>
                <p className="text-xs sm:text-[13px] text-[#b4b1a9] leading-relaxed line-clamp-2">
                  {puzzleError
                    ? "Check your connection and try again shortly."
                    : dailyPuzzle
                      ? puzzleProgress?.status === "solved" || puzzleProgress?.status === "assisted"
                        ? dailyPuzzle.themes.slice(0, 3).map(formatPuzzleTheme).join(" · ")
                        : "Find the best tactical move in today’s featured position."
                      : "Preparing today’s tactic…"}
                </p>
                {puzzleProgress && puzzleProgress.status !== "unattempted" && (
                  <span className="inline-block text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md bg-[#81b64c]/20 text-[#b7e88e]">
                    {puzzleProgress.status}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2 pt-1">
                <Link
                  href="/puzzles"
                  className="w-full min-[380px]:w-auto min-h-[42px] inline-flex items-center justify-center rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-5 py-2 text-sm font-extrabold text-[#1d2817] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
                >
                  {puzzleProgress?.status === "solved" ? "Review Puzzle" : "Solve Puzzle"}
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* Prominent Free Board Analysis Card with real MiniBoard */}
        <Link
          href="/analyse"
          className="rounded-2xl border border-[#3f4a36] bg-gradient-to-br from-[#232b1f] via-[#22211e] to-[#1a1916] hover:border-[#81b64c] p-3.5 sm:p-4 flex items-center gap-3.5 sm:gap-5 transition-all group shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
        >
          <div className="w-[88px] sm:w-[112px] lg:w-[124px] shrink-0 rounded-xl overflow-hidden bg-[#1b1a17] ring-1 ring-[#3b3e34] group-hover:ring-[#81b64c] transition-all">
            <MiniBoard fen="r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3" />
          </div>
          <div className="min-w-0 flex-1 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2.5 sm:gap-4">
            <div className="min-w-0">
              <span className="text-[10px] sm:text-[11px] font-bold uppercase tracking-wider text-[#a5ce76]">
                Analysis Board
              </span>
              <h2 className="text-base sm:text-lg font-extrabold text-white group-hover:text-[#a5ce76] transition-colors leading-snug mt-0.5">
                Free Board Analysis
              </h2>
              <p className="text-xs sm:text-[13px] text-[#b4b1a9] mt-0.5 line-clamp-2">
                Analyze any PGN, FEN, or live variation with Stockfish &amp; AI coach.
              </p>
            </div>
            <span className="w-fit shrink-0 min-h-[40px] inline-flex items-center rounded-xl bg-[#81b64c] group-hover:bg-[#72a342] px-4 sm:px-5 text-xs sm:text-sm font-extrabold text-[#1d2817] transition-colors whitespace-nowrap">
              Open Board →
            </span>
          </div>
        </Link>

        {/* Opening Repertoire Preview */}
        <section aria-label="Opening repertoire preview">
          <div className="rounded-2xl bg-[#262522] sm:border sm:border-[#363430] p-3 sm:p-4 flex flex-col justify-between gap-2">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9e9b94]">Opening Repertoire</p>
              <Link href="/repertoire" className="text-xs font-bold text-[#81b64c] hover:text-[#a5ce76] shrink-0 py-1 px-1 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]">
                Explore →
              </Link>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {[
                { label: "White", item: repertoireSummary.white.mostFrequent },
                { label: "Black", item: repertoireSummary.black.mostFrequent },
              ].map(({ label, item }) => (
                <div key={label} className="rounded-xl bg-[#1b1a17] px-2.5 py-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[#9e9b94]">{label}</span>
                  {item ? (
                    <>
                      <p className="text-xs font-bold text-white truncate mt-0.5" title={item.name}>
                        {item.name}
                      </p>
                      <p className="text-[11px] text-[#a5ce76] mt-0.5 tabular-nums">
                        {item.winRate}% · {item.games}G
                      </p>
                    </>
                  ) : (
                    <p className="text-[11px] text-[#9e9b94] mt-0.5">No data yet</p>
                  )}
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Quick Analytics: Competitive Chess.com vs Bot Stats */}
        <section className="grid grid-cols-2 gap-2.5 sm:gap-3" aria-label="Quick analytics">
          <QuickStatPanel
            title="Chess.com"
            subtitle={username ? `${chessComStats.games} games` : "Not connected"}
            stats={chessComStats}
          />
          <QuickStatPanel
            title="Bots"
            subtitle="Local matches"
            stats={botStats}
          />
        </section>

        {/* Recent Games Feed (Latest 4 unified games) */}
        <section className="rounded-2xl bg-[#262522] sm:border sm:border-[#363430] p-3.5 sm:p-4 flex flex-col gap-2" aria-label="Recent games">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm sm:text-base font-bold text-white">Recent Games</h2>
            <Link href="/history" className="text-xs font-bold text-[#81b64c] hover:text-[#a5ce76] py-1 px-1 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]">
              View All →
            </Link>
          </div>

          {openError && (
            <div role="alert" className="rounded-xl border border-red-500/30 bg-red-950/30 px-3 py-2 text-xs text-red-200">
              {openError}
            </div>
          )}

          {recentGames.length === 0 ? (
            <div className="rounded-xl bg-[#1b1a17] p-5 text-center text-xs text-[#9e9b94]">
              No recent games yet. Play a bot match or connect your Chess.com profile!
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {recentGames.map((game) => {
                const status = analysisStatuses[game.sourceId];
                const whiteIsPlayer = game.playerColor === "white";
                const whiteName = whiteIsPlayer ? game.playerName : game.opponentName;
                const whiteRating = whiteIsPlayer ? game.playerRating : game.opponentRating;
                const blackName = whiteIsPlayer ? game.opponentName : game.playerName;
                const blackRating = whiteIsPlayer ? game.opponentRating : game.playerRating;
                return (
                  <button
                    key={game.uid}
                    type="button"
                    onClick={() => void handleOpenGame(game)}
                    className="w-full text-left rounded-xl bg-[#1b1a17] hover:bg-[#2a2824] border border-[#363430]/80 hover:border-[#81b64c]/60 p-3 flex flex-col gap-2 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                  >
                    <div className="flex flex-col gap-1 min-w-0">
                      <div className="flex items-center justify-between gap-2 min-w-0">
                        <div className="flex items-center gap-2 min-w-0">
                          <span aria-hidden="true" className="size-2.5 rounded-sm bg-[#f5f2eb] border border-[#918a7e] shrink-0" />
                          <span className="sr-only">White:</span>
                          <span className="text-xs sm:text-sm font-bold text-white truncate">{whiteName}</span>
                        </div>
                        <span className="text-xs font-mono text-[#a8a6a2] tabular-nums shrink-0">
                          {whiteRating ?? "—"}
                        </span>
                      </div>
                      <div className="flex items-center justify-between gap-2 min-w-0">
                        <div className="flex items-center gap-2 min-w-0">
                          <span aria-hidden="true" className="size-2.5 rounded-sm bg-[#171614] border border-[#918a7e] shrink-0" />
                          <span className="sr-only">Black:</span>
                          <span className="text-xs sm:text-sm font-bold text-white truncate">{blackName}</span>
                        </div>
                        <span className="text-xs font-mono text-[#a8a6a2] tabular-nums shrink-0">
                          {blackRating ?? "—"}
                        </span>
                      </div>
                    </div>

                    <div className="pt-2 border-t border-[#363430]/60 flex items-center justify-between gap-2 text-xs">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="font-mono text-[#b9b6af] truncate">{game.timeControlLabel}</span>
                        <span className="text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-[#262522] text-[#a8a6a2] shrink-0">
                          {game.source === "bot" ? "Bot" : "Chess.com"}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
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
                        <span className="text-[11px] font-semibold text-[#a5ce76]">
                          {status === "completed" ? "Reviewed" : "Review ↗"}
                        </span>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </section>
      </div>
      <QuickGuideModal open={guideOpen} onClose={() => setGuideOpen(false)} />
    </NavigationShell>
  );
}
