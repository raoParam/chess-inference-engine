"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import NavigationShell from "@/components/NavigationShell";
import { useChessCom } from "@/lib/ChessComContext";
import { loadBotGames, type BotGameRecord } from "@/lib/bots/botStorage";
import { mergeUnifiedGames, openUnifiedGame, type UnifiedGame } from "@/lib/history/unifiedGames";
import {
  MIN_OPENING_SAMPLE,
  buildRepertoireSummary,
  type OpeningAggregate,
} from "@/lib/repertoire/openingStats";
import { fetchLifetimeChessComGames, readCachedLifetimeGames } from "@/lib/repertoire/lifetimeArchives";
import { loadOpeningBook } from "@/lib/openingBook";

function WdlBar({ wins, draws, losses, height = "h-2.5" }: { wins: number; draws: number; losses: number; height?: string }) {
  const total = wins + draws + losses;
  const winPct = total ? (wins / total) * 100 : 0;
  const drawPct = total ? (draws / total) * 100 : 0;
  const lossPct = total ? (losses / total) * 100 : 0;

  return (
    <div
      role="img"
      aria-label={`${wins} wins, ${draws} draws, ${losses} losses`}
      className={`w-full ${height} rounded-full bg-[#1b1a17] overflow-hidden flex`}
    >
      {winPct > 0 && <div style={{ width: `${winPct}%` }} className="bg-[#81b64c] transition-[width] duration-300" />}
      {drawPct > 0 && <div style={{ width: `${drawPct}%` }} className="bg-[#9e9b94] transition-[width] duration-300" />}
      {lossPct > 0 && <div style={{ width: `${lossPct}%` }} className="bg-[#e07871] transition-[width] duration-300" />}
    </div>
  );
}

function TopOpeningsChart({
  entries,
  selectedKey,
  onSelect,
}: {
  entries: OpeningAggregate[];
  selectedKey?: string;
  onSelect: (entry: OpeningAggregate) => void;
}) {
  const top = entries.filter((e) => e.identified).slice(0, 8);
  if (top.length === 0) return null;
  const maxGames = Math.max(...top.map((e) => e.games), 1);

  return (
    <section className="rounded-2xl border border-[#363430] bg-[#262522] p-4 flex flex-col gap-3" aria-label="Top openings bar chart">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm sm:text-base font-bold text-white">Top Openings Breakdown</h2>
          <p className="text-xs text-[#a8a6a2]">Bar length shows frequency; segments show wins, draws &amp; losses.</p>
        </div>
        <div className="flex items-center gap-3 text-[11px] font-semibold text-[#c3c0b9]">
          <span className="inline-flex items-center gap-1.5"><i className="size-2.5 rounded-sm bg-[#81b64c]" aria-hidden="true" />Win</span>
          <span className="inline-flex items-center gap-1.5"><i className="size-2.5 rounded-sm bg-[#9e9b94]" aria-hidden="true" />Draw</span>
          <span className="inline-flex items-center gap-1.5"><i className="size-2.5 rounded-sm bg-[#e07871]" aria-hidden="true" />Loss</span>
        </div>
      </div>

      <div className="flex flex-col gap-2">
        {top.map((entry) => {
          const widthPct = Math.max(6, (entry.games / maxGames) * 100);
          const decided = entry.wins + entry.draws + entry.losses || 1;
          const winW = (entry.wins / decided) * 100;
          const drawW = (entry.draws / decided) * 100;
          const lossW = (entry.losses / decided) * 100;
          const active = selectedKey === entry.key;

          return (
            <button
              key={entry.key}
              type="button"
              onClick={() => onSelect(entry)}
              className={`w-full text-left rounded-xl px-2.5 py-2 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                active ? "bg-[#313a29]" : "hover:bg-[#2d2b27]"
              }`}
            >
              <div className="flex items-center justify-between gap-2 text-xs mb-1">
                <span className="font-semibold text-white truncate min-w-0">
                  {entry.name}
                </span>
                <span className="shrink-0 font-mono text-[11px] tabular-nums text-[#c3c0b9]">
                  {entry.games}G · <span className="text-[#a5ce76] font-bold">{entry.winRate}%</span>
                </span>
              </div>
              <div className="w-full h-3 rounded-md bg-[#1b1a17] overflow-hidden">
                <div style={{ width: `${widthPct}%` }} className="h-full flex rounded-md overflow-hidden transition-[width] duration-300">
                  {winW > 0 && <div style={{ width: `${winW}%` }} className="bg-[#81b64c]" title={`Wins: ${entry.wins}`} />}
                  {drawW > 0 && <div style={{ width: `${drawW}%` }} className="bg-[#9e9b94]" title={`Draws: ${entry.draws}`} />}
                  {lossW > 0 && <div style={{ width: `${lossW}%` }} className="bg-[#e07871]" title={`Losses: ${entry.losses}`} />}
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}

export default function RepertoirePage(): React.JSX.Element {
  const router = useRouter();
  const { games: currentMonthGames, username } = useChessCom();
  const [botGames, setBotGames] = useState<BotGameRecord[]>([]);
  const [lifetimeGames, setLifetimeGames] = useState<UnifiedGame[]>([]);
  const [lifetimeLoading, setLifetimeLoading] = useState(false);
  const [lifetimeProgress, setLifetimeProgress] = useState<{ loaded: number; total: number } | null>(null);
  const [lifetimeError, setLifetimeError] = useState<string | null>(null);
  const [archiveCount, setArchiveCount] = useState<number>(0);
  const [bookLoaded, setBookLoaded] = useState(false);
  const [referenceNow] = useState(() => Date.now());

  const [colorTab, setColorTab] = useState<"white" | "black">("white");
  const [sourceFilter, setSourceFilter] = useState<"all" | "chesscom" | "bot">("all");
  const [formatFilter, setFormatFilter] = useState<string>("all");
  const [periodFilter, setPeriodFilter] = useState<"all" | "30d" | "7d">("all");
  const [selectedOpening, setSelectedOpening] = useState<OpeningAggregate | null>(null);
  const [openError, setOpenError] = useState<string | null>(null);

  useEffect(() => {
    const id = requestAnimationFrame(() => setBotGames(loadBotGames()));
    void loadOpeningBook().then(() => setBookLoaded(true));
    return () => cancelAnimationFrame(id);
  }, []);

  const loadLifetime = useCallback(
    async (forceRefresh = false, signal?: AbortSignal) => {
      if (!username) {
        setLifetimeGames([]);
        setArchiveCount(0);
        setLifetimeError(null);
        return;
      }

      if (!forceRefresh) {
        const cached = readCachedLifetimeGames(username);
        if (cached) {
          setLifetimeGames(cached.games);
          setArchiveCount(cached.archiveCount);
        }
      }

      setLifetimeLoading(true);
      setLifetimeError(null);
      setLifetimeProgress(null);
      try {
        const res = await fetchLifetimeChessComGames(username, {
          forceRefresh,
          signal,
          onProgress: (loaded, total) => setLifetimeProgress({ loaded, total }),
        });
        if (!signal?.aborted) {
          setLifetimeGames(res.games);
          setArchiveCount(res.archiveCount);
        }
      } catch (err) {
        if (!signal?.aborted) {
          setLifetimeError(err instanceof Error ? err.message : "Could not load full Chess.com archive.");
        }
      } finally {
        if (!signal?.aborted) {
          setLifetimeLoading(false);
          setLifetimeProgress(null);
        }
      }
    },
    [username]
  );

  useEffect(() => {
    const controller = new AbortController();
    const raf = requestAnimationFrame(() => {
      void loadLifetime(false, controller.signal);
    });
    return () => {
      cancelAnimationFrame(raf);
      controller.abort();
    };
  }, [loadLifetime]);

  const allGames = useMemo(() => {
    const mergedRecent = mergeUnifiedGames(currentMonthGames, botGames, username);
    if (!lifetimeGames.length) return mergedRecent;
    // Deduplicate by uid, preferring mergedRecent when available (since it retains full PGN)
    const map = new Map<string, UnifiedGame>();
    for (const g of lifetimeGames) map.set(g.uid, g);
    for (const g of mergedRecent) map.set(g.uid, g);
    return Array.from(map.values()).sort((a, b) => b.playedAtMs - a.playedAtMs);
  }, [currentMonthGames, botGames, username, lifetimeGames]);

  const timeFormats = useMemo(
    () => Array.from(new Set(allGames.map((g) => g.timeClass).filter(Boolean))),
    [allGames]
  );

  const filteredGames = useMemo(() => {
    const cutoff =
      periodFilter === "7d"
        ? referenceNow - 7 * 86400 * 1000
        : periodFilter === "30d"
          ? referenceNow - 30 * 86400 * 1000
          : 0;
    return allGames.filter((g) => {
      if (sourceFilter !== "all" && g.source !== sourceFilter) return false;
      if (formatFilter !== "all" && g.timeClass !== formatFilter) return false;
      if (cutoff > 0 && g.playedAtMs < cutoff) return false;
      return true;
    });
  }, [allGames, sourceFilter, formatFilter, periodFilter, referenceNow]);

  const summary = useMemo(() => {
    void bookLoaded;
    return buildRepertoireSummary(filteredGames);
  }, [filteredGames, bookLoaded]);

  const activeRepertoire = colorTab === "white" ? summary.white : summary.black;
  const activeTotals = useMemo(() => {
    let wins = 0;
    let draws = 0;
    let losses = 0;
    for (const e of activeRepertoire.entries) {
      wins += e.wins;
      draws += e.draws;
      losses += e.losses;
    }
    const decided = wins + draws + losses;
    return {
      wins,
      draws,
      losses,
      winRate: decided ? Math.round((wins / decided) * 100) : 0,
      drawRate: decided ? Math.round((draws / decided) * 100) : 0,
      lossRate: decided ? Math.round((losses / decided) * 100) : 0,
    };
  }, [activeRepertoire.entries]);

  const handleOpenGame = async (game: UnifiedGame) => {
    setOpenError(null);
    if (!game.rawChessCom && !game.rawBot) {
      setOpenError("Full move list for older archive games can be opened from Game History after syncing that month.");
      return;
    }
    try {
      await openUnifiedGame(game, router);
    } catch (err) {
      setOpenError(err instanceof Error ? err.message : "Could not open game.");
    }
  };

  return (
    <NavigationShell>
      <div className="flex-1 w-full max-w-6xl mx-auto p-3 sm:p-5 lg:p-6 flex flex-col gap-4">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div className="min-w-0">
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Opening Repertoire</h1>
            <p className="text-xs sm:text-sm text-[#a8a6a2] mt-1">
              {summary.totalAnalyzed.toLocaleString()} lifetime {summary.totalAnalyzed === 1 ? "game" : "games"} grouped by opening family
              {archiveCount > 0 ? ` (${archiveCount} monthly archives)` : ""}.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {username && (
              <button
                type="button"
                disabled={lifetimeLoading}
                onClick={() => void loadLifetime(true)}
                className="min-h-[40px] rounded-xl border border-[#484541] bg-[#262522] hover:bg-[#32302b] disabled:opacity-50 px-3 py-2 text-xs font-bold text-[#e0deda] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
              >
                {lifetimeLoading
                  ? lifetimeProgress
                    ? `Syncing ${lifetimeProgress.loaded}/${lifetimeProgress.total}…`
                    : "Syncing…"
                  : "Refresh Lifetime"}
              </button>
            )}
            <select
              aria-label="Filter game source"
              value={sourceFilter}
              onChange={(e) => {
                setSourceFilter(e.target.value as "all" | "chesscom" | "bot");
                setSelectedOpening(null);
              }}
              className="min-h-[40px] rounded-xl border border-[#363430] bg-[#1b1a17] px-3 py-2 text-xs font-semibold text-white [color-scheme:dark] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
            >
              <option value="all">All Sources</option>
              <option value="chesscom">Chess.com</option>
              <option value="bot">Bot Games</option>
            </select>
            <select
              aria-label="Filter time format"
              value={formatFilter}
              onChange={(e) => {
                setFormatFilter(e.target.value);
                setSelectedOpening(null);
              }}
              className="min-h-[40px] rounded-xl border border-[#363430] bg-[#1b1a17] px-3 py-2 text-xs font-semibold text-white capitalize [color-scheme:dark] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
            >
              <option value="all">All Formats</option>
              {timeFormats.map((fmt) => (
                <option key={fmt} value={fmt}>{fmt}</option>
              ))}
            </select>
            <select
              aria-label="Filter time period"
              value={periodFilter}
              onChange={(e) => {
                setPeriodFilter(e.target.value as "all" | "30d" | "7d");
                setSelectedOpening(null);
              }}
              className="min-h-[40px] rounded-xl border border-[#363430] bg-[#1b1a17] px-3 py-2 text-xs font-semibold text-white [color-scheme:dark] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
            >
              <option value="all">Lifetime</option>
              <option value="30d">Last 30 Days</option>
              <option value="7d">Last 7 Days</option>
            </select>
          </div>
        </header>

        {lifetimeLoading && lifetimeProgress && (
          <div role="status" aria-live="polite" className="rounded-xl border border-[#363430] bg-[#262522] p-3 flex flex-col gap-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#c3c0b9] font-medium">Loading lifetime Chess.com opening archives…</span>
              <span className="font-mono font-bold text-[#a5ce76] tabular-nums">
                {lifetimeProgress.loaded} / {lifetimeProgress.total}
              </span>
            </div>
            <div className="h-1.5 w-full rounded-full bg-[#1b1a17] overflow-hidden">
              <div
                className="h-full bg-[#81b64c] transition-[width] duration-200"
                style={{ width: `${Math.round((lifetimeProgress.loaded / Math.max(1, lifetimeProgress.total)) * 100)}%` }}
              />
            </div>
          </div>
        )}

        {(lifetimeError || openError) && (
          <div role="alert" className="rounded-xl border border-red-500/30 bg-red-950/30 px-4 py-3 text-xs sm:text-sm text-red-200">
            {openError || lifetimeError}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-1 p-1 rounded-xl bg-[#262522] border border-[#363430] w-fit" role="tablist" aria-label="Repertoire color">
            {(["white", "black"] as const).map((color) => (
              <button
                key={color}
                type="button"
                role="tab"
                aria-selected={colorTab === color}
                onClick={() => {
                  setColorTab(color);
                  setSelectedOpening(null);
                }}
                className={`min-h-[40px] px-4 py-2 rounded-lg text-xs font-bold capitalize transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                  colorTab === color ? "bg-[#81b64c] text-[#1d2817]" : "text-[#b9b6af] hover:text-white"
                }`}
              >
                As {color} ({(color === "white" ? summary.white.totalGames : summary.black.totalGames).toLocaleString()})
              </button>
            ))}
          </div>

          {activeRepertoire.totalGames > 0 && (
            <div className="flex-1 min-w-[220px] max-w-md flex flex-col gap-1">
              <div className="flex items-center justify-between text-[11px] font-mono tabular-nums text-[#c3c0b9]">
                <span className="text-[#a5ce76] font-bold">{activeTotals.winRate}% W ({activeTotals.wins})</span>
                <span>{activeTotals.drawRate}% D ({activeTotals.draws})</span>
                <span className="text-[#e07871] font-bold">{activeTotals.lossRate}% L ({activeTotals.losses})</span>
              </div>
              <WdlBar wins={activeTotals.wins} draws={activeTotals.draws} losses={activeTotals.losses} height="h-2" />
            </div>
          )}
        </div>

        {/* Highlights row */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 sm:gap-3">
          {[
            { label: "Most Played", item: activeRepertoire.mostFrequent, tone: "text-white" },
            { label: `Best (≥${MIN_OPENING_SAMPLE} games)`, item: activeRepertoire.bestPerforming, tone: "text-[#a5ce76]" },
            { label: `Needs Work (≥${MIN_OPENING_SAMPLE} games)`, item: activeRepertoire.weakestPerforming, tone: "text-[#e07871]" },
          ].map(({ label, item, tone }) => (
            <div key={label} className="rounded-2xl border border-[#363430] bg-[#262522] p-3.5 flex flex-col gap-2">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9e9b94]">{label}</p>
                {item ? (
                  <>
                    <p className={`text-sm font-bold mt-1 truncate ${tone}`} title={item.name}>
                      {item.name}
                    </p>
                    <p className="text-xs text-[#b9b6af] mt-0.5 tabular-nums">
                      {item.winRate}% win · {item.games.toLocaleString()} {item.games === 1 ? "game" : "games"}
                    </p>
                  </>
                ) : (
                  <p className="text-xs text-[#9e9b94] mt-1.5">Not enough games yet</p>
                )}
              </div>
              {item && <WdlBar wins={item.wins} draws={item.draws} losses={item.losses} height="h-1.5" />}
            </div>
          ))}
        </div>

        {/* Visual Bar Chart of Top Openings */}
        <TopOpeningsChart
          entries={activeRepertoire.entries}
          selectedKey={selectedOpening?.key}
          onSelect={(entry) => {
            setSelectedOpening((prev) => (prev?.key === entry.key ? null : entry));
            requestAnimationFrame(() => {
              document.getElementById(`opening-row-${entry.key}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
            });
          }}
        />

        {/* Accordion Opening List (FAQ-style dropdown directly below each opening) */}
        <div className="rounded-2xl border border-[#363430] bg-[#262522] overflow-hidden">
          {activeRepertoire.entries.length === 0 ? (
            <div className="p-8 text-center flex flex-col items-center gap-3 text-sm text-[#a8a6a2]">
              <p>No {colorTab} games match the current filter.</p>
              {!username && (
                <Link
                  href="/profile"
                  className="min-h-[40px] inline-flex items-center rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-4 py-2 text-xs font-extrabold text-[#1d2817]"
                >
                  Connect Chess.com
                </Link>
              )}
            </div>
          ) : (
            <div className="divide-y divide-[#363430]">
              {activeRepertoire.entries.map((entry) => {
                const expanded = selectedOpening?.key === entry.key;
                const decided = entry.wins + entry.draws + entry.losses;
                return (
                  <div key={entry.key} id={`opening-row-${entry.key}`} className="scroll-mt-4">
                    <button
                      type="button"
                      aria-expanded={expanded}
                      onClick={() => setSelectedOpening((prev) => (prev?.key === entry.key ? null : entry))}
                      className={`w-full text-left p-3.5 sm:p-4 flex flex-col gap-2 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[#81b64c] ${
                        expanded ? "bg-[#2e3528]" : "hover:bg-[#2c2a26]"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-3">
                        <div className="min-w-0 flex-1">
                          <span className={`block text-sm sm:text-[15px] font-bold truncate ${entry.identified ? "text-white" : "text-[#9e9b94] italic"}`}>
                            {entry.name}
                          </span>
                          <div className="flex items-center gap-3 mt-1 text-xs text-[#a8a6a2] tabular-nums">
                            <span>{entry.games.toLocaleString()} {entry.games === 1 ? "game" : "games"}</span>
                            <span className="text-[#a5ce76] font-semibold">{entry.wins}W</span>
                            <span>{entry.draws}D</span>
                            <span className="text-[#e07871] font-semibold">{entry.losses}L</span>
                          </div>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          <div className="text-right">
                            <span className="text-base font-extrabold text-white tabular-nums">{entry.winRate}%</span>
                            <span className="block text-[10px] text-[#9e9b94] uppercase tracking-wider">Win</span>
                          </div>
                          <svg
                            className={`size-4 text-[#a8a6a2] transition-transform duration-200 ${expanded ? "rotate-180 text-[#a5ce76]" : ""}`}
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2.2"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            aria-hidden="true"
                          >
                            <path d="M6 9l6 6 6-6" />
                          </svg>
                        </div>
                      </div>
                      <WdlBar wins={entry.wins} draws={entry.draws} losses={entry.losses} height="h-1.5" />
                    </button>

                    {expanded && (
                      <div className="bg-[#1b1a17] border-t border-[#363430]/80 p-3.5 sm:p-4 flex flex-col gap-3.5">
                        {/* Proportional W/D/L chart + stats grid */}
                        <div className="rounded-xl border border-[#363430] bg-[#262522] p-3.5 flex flex-col gap-3">
                          <div className="flex items-center justify-between gap-2 text-xs">
                            <span className="font-bold text-white">Performance Breakdown</span>
                            <span className="text-[#9e9b94] tabular-nums">{decided.toLocaleString()} decided as {entry.color}</span>
                          </div>
                          <WdlBar wins={entry.wins} draws={entry.draws} losses={entry.losses} height="h-3.5" />
                          <div className="grid grid-cols-3 gap-2">
                            <div className="rounded-lg bg-[#1b1a17] p-2.5 text-center tabular-nums">
                              <p className="text-base font-extrabold text-[#a5ce76]">{entry.winRate}%</p>
                              <p className="text-[11px] text-[#a8a6a2] mt-0.5">{entry.wins} Wins</p>
                            </div>
                            <div className="rounded-lg bg-[#1b1a17] p-2.5 text-center tabular-nums">
                              <p className="text-base font-extrabold text-[#d1cec7]">{entry.drawRate}%</p>
                              <p className="text-[11px] text-[#a8a6a2] mt-0.5">{entry.draws} Draws</p>
                            </div>
                            <div className="rounded-lg bg-[#1b1a17] p-2.5 text-center tabular-nums">
                              <p className="text-base font-extrabold text-[#e07871]">{entry.lossRate}%</p>
                              <p className="text-[11px] text-[#a8a6a2] mt-0.5">{entry.losses} Losses</p>
                            </div>
                          </div>
                        </div>

                        {/* Sample Games */}
                        {entry.sampleGames.length > 0 && (
                          <div className="flex flex-col gap-1.5">
                            <h3 className="text-[11px] font-bold uppercase tracking-wider text-[#9e9b94] px-0.5">
                              Recent Games
                            </h3>
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                              {entry.sampleGames.map((g) => (
                                <button
                                  key={g.uid}
                                  type="button"
                                  onClick={() => void handleOpenGame(g)}
                                  className="w-full text-left rounded-xl border border-[#363430]/80 bg-[#262522] hover:bg-[#2f2d28] hover:border-[#81b64c]/60 p-3 flex items-center justify-between gap-2 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                                >
                                  <div className="min-w-0">
                                    <p className="text-xs font-bold text-white truncate">
                                      vs {g.opponentName} {g.opponentRating ? `(${g.opponentRating})` : ""}
                                    </p>
                                    <p className="text-[11px] text-[#9e9b94] mt-0.5">
                                      {g.source === "bot" ? "Bot" : "Chess.com"} · {g.timeControlLabel}
                                    </p>
                                  </div>
                                  <span
                                    className={`shrink-0 text-[11px] font-bold capitalize px-2 py-0.5 rounded ${
                                      g.result === "win"
                                        ? "bg-[#81b64c]/20 text-[#a5ce76]"
                                        : g.result === "loss"
                                          ? "bg-[#e07871]/20 text-[#e07871]"
                                          : "bg-[#363430] text-[#d1cec7]"
                                    }`}
                                  >
                                    {g.result}
                                  </span>
                                </button>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </NavigationShell>
  );
}
