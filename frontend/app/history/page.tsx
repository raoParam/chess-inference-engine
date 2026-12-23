"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import NavigationShell from "@/components/NavigationShell";
import { MiniBoard } from "@/components/MiniBoard";
import { useChessCom } from "@/lib/ChessComContext";
import { getLatestAnalysis, subscribeAnalysisStatus, type StoredAnalysisStatus } from "@/lib/analysisStorage";
import { BOTS } from "@/lib/bots/botConfig";
import { loadBotGames, type BotGameRecord } from "@/lib/bots/botStorage";
import { mergeUnifiedGames, openUnifiedGame, type UnifiedGame } from "@/lib/history/unifiedGames";
import "../game-library.css";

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
        <svg className={`size-4 shrink-0 text-[#aeb1a3] transition-transform duration-150 ${open ? "rotate-180" : ""}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M6 9l6 6 6-6" />
        </svg>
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

function UnifiedGameCard({ game, status, onOpen }: {
  game: UnifiedGame; status?: StoredAnalysisStatus; onOpen: () => void;
}) {
  const isWhite = game.playerColor === "white";
  const date = game.playedAtMs ? new Date(game.playedAtMs) : null;
  const action = status === "completed" ? "Reviewed" : status === "analyzing" ? "Analyzing…" : status === "failed" ? "Retry analysis" : "Review game";

  return (
    <button type="button" onClick={onOpen} className="library-card">
      <div className="library-card-board">
        <MiniBoard fen={game.fen} pgn={game.pgn} flipped={!isWhite} />
      </div>
      <div className="library-card-content">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs sm:text-sm font-medium text-[#b9bdaf] capitalize truncate">
            {game.source === "bot" ? `Bot · ${game.timeControlLabel}` : [game.timeClass, game.timeControlLabel].filter(Boolean).join(" · ")}
          </span>
          <span className={`library-result ${game.result}`}>{game.result}</span>
        </div>
        <div className="library-players">
          {[
            { name: game.playerName, rating: game.playerRating, white: isWhite },
            { name: game.opponentName, rating: game.opponentRating, white: !isWhite },
          ].map((row, i) => (
            <div key={i} className="flex items-center gap-2 min-w-0">
              <span className={`library-color ${row.white ? "white" : "black"}`} aria-label={row.white ? "White" : "Black"} />
              <span className="truncate font-semibold text-[#f0f1e9]">{row.name}</span>
              <span className="ml-auto text-xs text-[#afb2a6] tabular-nums">{row.rating ?? "—"}</span>
            </div>
          ))}
        </div>
        <div className="library-opening">
          <p className="text-sm leading-snug font-medium text-[#e2e4d8] line-clamp-2" title={game.openingName || undefined}>
            {game.source === "bot"
              ? `${game.rawBot?.reason || "Bot Match"} · ${game.botTier || ""}`
              : game.openingName || "Opening unavailable"}
          </p>
          <p className="mt-1 text-xs text-[#a7ab9e]">
            {[game.source === "bot" ? "Bot Game" : game.rated ? "Rated" : "Unrated", `${game.scoreLabel} (W–B)`].filter(Boolean).join(" · ")}
          </p>
        </div>
        <div className="library-card-footer">
          <span className="text-xs text-[#aeb1a3]">
            {date ? `${date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })} · ${date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}` : "Date unavailable"}
          </span>
          <span className="text-xs font-semibold text-[#b9dd95]">{action} <span aria-hidden="true">↗</span></span>
        </div>
      </div>
    </button>
  );
}

export default function HistoryPage(): React.JSX.Element {
  const router = useRouter();
  const { profile, username, games: chessComGames, isRestoring, isSyncing, error, selectedYear, selectedMonth, lastSyncedAt, sync } = useChessCom();

  const [botGames, setBotGames] = useState<BotGameRecord[]>([]);
  const [sourceFilter, setSourceFilter] = useState<"all" | "chesscom" | "bot">("all");
  const [resultFilter, setResultFilter] = useState("all");
  const [formatFilter, setFormatFilter] = useState("all");
  const [botFilter, setBotFilter] = useState("all");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [visibleCount, setVisibleCount] = useState(12);
  const [analysisStatuses, setAnalysisStatuses] = useState<Record<string, StoredAnalysisStatus>>({});
  const [openError, setOpenError] = useState<string | null>(null);

  const openingGamesRef = useRef(new Set<string>());
  const sentinelRef = useRef<HTMLDivElement>(null);
  const autoSyncTriggeredRef = useRef(false);

  const now = new Date();
  const year = selectedYear ?? now.getFullYear();
  const month = selectedMonth ?? now.getMonth() + 1;

  useEffect(() => {
    const id = requestAnimationFrame(() => setBotGames(loadBotGames()));
    return () => cancelAnimationFrame(id);
  }, []);

  // Sensible auto-refresh when visiting /history if last sync is > 5 minutes old
  useEffect(() => {
    if (autoSyncTriggeredRef.current || !username || isRestoring || isSyncing) return;
    if (!lastSyncedAt || Date.now() - lastSyncedAt > 5 * 60 * 1000) {
      autoSyncTriggeredRef.current = true;
      void sync(year, month);
    }
  }, [username, isRestoring, isSyncing, lastSyncedAt, sync, year, month]);

  const unifiedGames = useMemo(
    () => mergeUnifiedGames(chessComGames, botGames, username),
    [chessComGames, botGames, username]
  );

  const accountChessComCount = useMemo(
    () => unifiedGames.filter((g) => g.source === "chesscom").length,
    [unifiedGames]
  );
  const accountBotCount = useMemo(
    () => unifiedGames.filter((g) => g.source === "bot").length,
    [unifiedGames]
  );
  const activeAdvancedFilterCount =
    (resultFilter !== "all" ? 1 : 0) +
    (formatFilter !== "all" ? 1 : 0) +
    (botFilter !== "all" ? 1 : 0);

  const filteredGames = useMemo(() => {
    const q = search.trim().toLowerCase();
    return unifiedGames.filter((game) => {
      if (sourceFilter !== "all" && game.source !== sourceFilter) return false;
      if (resultFilter !== "all" && game.result !== resultFilter) return false;
      if (formatFilter !== "all" && game.timeClass !== formatFilter) return false;
      if (botFilter !== "all" && game.botId !== botFilter) return false;
      if (q && !game.opponentName.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [unifiedGames, sourceFilter, resultFilter, formatFilter, botFilter, search]);

  const timeClasses = useMemo(
    () => Array.from(new Set(unifiedGames.map((g) => g.timeClass).filter(Boolean))),
    [unifiedGames]
  );

  useEffect(() => {
    let cancelled = false;
    if (unifiedGames.length === 0) return;
    void Promise.all(unifiedGames.map(async (g) => [g.sourceId, await getLatestAnalysis(g.sourceId)] as const)).then((entries) => {
      if (!cancelled) {
        setAnalysisStatuses(Object.fromEntries(entries.filter(([, r]) => r?.status).map(([id, r]) => [id, r!.status])));
      }
    });
    return () => { cancelled = true; };
  }, [unifiedGames]);

  useEffect(() => subscribeAnalysisStatus((uuid, status) => setAnalysisStatuses((curr) => ({ ...curr, [uuid]: status }))), []);

  // Infinite scroll sentinel (Instagram-style automatic loading on scroll)
  useEffect(() => {
    const el = sentinelRef.current;
    if (!el || visibleCount >= filteredGames.length) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setVisibleCount((prev) => Math.min(filteredGames.length, prev + 12));
        }
      },
      { rootMargin: "240px" }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [visibleCount, filteredGames.length]);

  const handleOpen = async (game: UnifiedGame) => {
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

  return (
    <NavigationShell>
      <div className="library-page w-full max-w-[1380px] mx-auto p-3 sm:p-5 lg:p-6 flex flex-col gap-3 sm:gap-4">
        <header className="flex items-start sm:items-end justify-between gap-3 flex-wrap">
          <div className="min-w-0">
            <p className="flex items-center gap-1.5 text-xs font-medium text-[#9e9b94]">
              <span className="h-1.5 w-1.5 rounded-full bg-[#81b64c]" />
              {username ? `${username}` : "Local Bot History"}
            </p>
            <h1 className="mt-0.5 text-2xl sm:text-3xl font-extrabold tracking-tight text-white">Game History</h1>
            {isSyncing && (
              <p className="inline-flex items-center gap-1.5 text-[11px] text-[#a5ce76] mt-0.5">
                <svg className="w-3 h-3 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />
                  <path d="M21 3v5h-5" />
                </svg>
                Syncing latest games…
              </p>
            )}
            {!isSyncing && lastSyncedAt && (
              <p className="text-[11px] text-[#9e9b94] mt-0.5">
                Synced {new Date(lastSyncedAt).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}
              </p>
            )}
          </div>
          <div className="flex items-center flex-wrap gap-2">
            {profile && username ? (
              <MonthPicker year={year} month={month} joined={profile.joined} disabled={isSyncing}
                onSelect={(y, m) => { setVisibleCount(12); setFormatFilter("all"); void sync(y, m); }} />
            ) : (
              <Link href="/profile" className="library-sync inline-flex">Connect Chess.com</Link>
            )}
          </div>
        </header>

        {(error || openError) && (
          <div role="alert" className="rounded-xl border border-red-500/30 bg-red-950/30 px-3.5 py-2.5 text-xs sm:text-sm text-red-200">
            {openError || error}
          </div>
        )}

        {/* Essential Filters (always visible) */}
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-2 flex-wrap">
            <div className="flex items-center gap-1 p-1 rounded-xl bg-[#262522] border border-[#363430] w-fit shrink-0" role="group" aria-label="Game source">
              {([
                { id: "all", label: `All (${unifiedGames.length})` },
                { id: "chesscom", label: `Chess.com (${accountChessComCount})` },
                { id: "bot", label: `Bots (${accountBotCount})` },
              ] as const).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  aria-pressed={sourceFilter === item.id}
                  onClick={() => { setSourceFilter(item.id); setVisibleCount(12); }}
                  className={`min-h-[38px] px-2.5 py-1.5 rounded-lg text-xs font-bold transition-colors ${sourceFilter === item.id ? "bg-[#81b64c] text-[#1d2817]" : "text-[#a8a6a2] hover:text-white"}`}
                >
                  {item.label}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2 flex-1 min-w-[160px]">
              <input
                value={search}
                onChange={(e) => { setSearch(e.target.value); setVisibleCount(12); }}
                placeholder="Search opponent"
                aria-label="Search opponent"
                className="flex-1 min-w-0 min-h-[40px] rounded-xl border border-[#363430] bg-[#1b1a17] px-3 py-2 text-xs text-white placeholder:text-[#9e9b94] outline-none focus:border-[#81b64c]"
              />
              <button
                type="button"
                aria-expanded={filtersOpen}
                onClick={() => setFiltersOpen((o) => !o)}
                className={`sm:hidden shrink-0 min-h-[40px] inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold transition-colors ${
                  filtersOpen || activeAdvancedFilterCount > 0
                    ? "border-[#81b64c] bg-[#263321] text-[#a5ce76]"
                    : "border-[#363430] bg-[#262522] text-[#d1cec7]"
                }`}
              >
                Filters
                {activeAdvancedFilterCount > 0 && (
                  <span className="rounded-full bg-[#81b64c] text-[#161512] text-[10px] font-extrabold px-1.5 leading-4">
                    {activeAdvancedFilterCount}
                  </span>
                )}
              </button>
            </div>
          </div>

          {/* Advanced Filters (collapsible on mobile, inline on sm+) */}
          <div className={`${filtersOpen ? "flex" : "hidden"} sm:flex flex-wrap gap-2 items-center p-2.5 sm:p-0 rounded-xl sm:rounded-none bg-[#262522] sm:bg-transparent`}>
            <div className="flex items-center gap-1 p-1 rounded-xl bg-[#1b1a17] sm:bg-[#262522] border border-[#363430] w-fit" role="group" aria-label="Filter result">
              {["all", "win", "loss", "draw"].map((value, i) => (
                <button key={value} type="button" aria-pressed={resultFilter === value}
                  onClick={() => { setResultFilter(value); setVisibleCount(12); }}
                  className={`min-h-[36px] px-2.5 py-1.5 rounded-lg text-xs font-bold transition-colors ${resultFilter === value ? "bg-[#81b64c] text-[#1d2817]" : "text-[#a8a6a2] hover:text-white"}`}>
                  {["All", "Wins", "Losses", "Draws"][i]}
                </button>
              ))}
            </div>

            {timeClasses.length > 0 && (
              <select
                value={formatFilter}
                onChange={(e) => { setFormatFilter(e.target.value); setVisibleCount(12); }}
                aria-label="Filter format"
                className="min-h-[40px] rounded-xl border border-[#363430] bg-[#1b1a17] sm:bg-[#262522] px-3 py-2 text-xs font-semibold text-[#e0deda] capitalize outline-none focus:border-[#81b64c] [color-scheme:dark]"
              >
                <option value="all">All formats</option>
                {timeClasses.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            )}

            {sourceFilter !== "chesscom" && accountBotCount > 0 && (
              <select
                value={botFilter}
                onChange={(e) => { setBotFilter(e.target.value); setVisibleCount(12); }}
                aria-label="Filter bot"
                className="min-h-[40px] rounded-xl border border-[#363430] bg-[#1b1a17] sm:bg-[#262522] px-3 py-2 text-xs font-semibold text-[#e0deda] outline-none focus:border-[#81b64c] [color-scheme:dark]"
              >
                <option value="all">All bots</option>
                {BOTS.map((b) => <option key={b.id} value={b.id}>{b.name} ({b.rating})</option>)}
              </select>
            )}

            {activeAdvancedFilterCount > 0 && (
              <button
                type="button"
                onClick={() => {
                  setResultFilter("all");
                  setFormatFilter("all");
                  setBotFilter("all");
                  setVisibleCount(12);
                }}
                className="min-h-[36px] text-xs font-semibold text-[#a8a6a2] hover:text-white px-2.5 py-1.5 rounded-lg"
              >
                Reset
              </button>
            )}
          </div>
        </div>

        <div className="flex items-center justify-between gap-3">
          <h2 className="text-sm sm:text-base font-bold text-white">Games</h2>
          <p className="text-[11px] text-[#9e9b94]" aria-live="polite">
            {isSyncing || isRestoring ? "Syncing…" : `${Math.min(visibleCount, filteredGames.length)} of ${filteredGames.length}`}
          </p>
        </div>

        {filteredGames.length === 0 ? (
          isRestoring || isSyncing ? (
            <div role="status" aria-live="polite" aria-label="Loading games" className="library-grid">
              {[0, 1, 2, 3].map((idx) => (
                <div key={idx} className="library-card motion-safe:animate-pulse pointer-events-none">
                  <div className="aspect-square rounded-md bg-[#262522]" />
                  <div className="flex flex-col gap-2.5">
                    <div className="h-4 w-16 rounded bg-[#262522]" />
                    <div className="h-4 w-3/4 rounded bg-[#262522]" />
                    <div className="h-3 w-1/2 rounded bg-[#262522]" />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="library-empty">
              {unifiedGames.length === 0
                ? "No games yet. Connect your Chess.com profile or play against a bot!"
                : "No games match these filters."}
            </div>
          )
        ) : (
          <>
            <div className="library-grid">
              {filteredGames.slice(0, visibleCount).map((game) => (
                <UnifiedGameCard
                  key={game.uid}
                  game={game}
                  status={analysisStatuses[game.sourceId]}
                  onOpen={() => void handleOpen(game)}
                />
              ))}
            </div>
            {visibleCount < filteredGames.length && (
              <div ref={sentinelRef} className="py-6 text-center text-xs text-[#9e9b94]" aria-live="polite">
                Loading more games…
              </div>
            )}
          </>
        )}
      </div>
    </NavigationShell>
  );
}
