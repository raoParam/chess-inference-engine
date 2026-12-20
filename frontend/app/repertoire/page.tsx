"use client";

import React, { useEffect, useMemo, useState } from "react";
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
import { loadOpeningBook } from "@/lib/openingBook";

export default function RepertoirePage(): React.JSX.Element {
  const router = useRouter();
  const { games: chessComGames, username, profile } = useChessCom();
  const [botGames, setBotGames] = useState<BotGameRecord[]>([]);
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

  const allGames = useMemo(
    () => mergeUnifiedGames(chessComGames, botGames, username),
    [chessComGames, botGames, username]
  );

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

  const handleOpenGame = async (game: UnifiedGame) => {
    setOpenError(null);
    try {
      await openUnifiedGame(game, router, profile?.avatar);
    } catch (err) {
      setOpenError(err instanceof Error ? err.message : "Could not open game.");
    }
  };

  return (
    <NavigationShell>
      <div className="flex-1 w-full max-w-6xl mx-auto p-4 sm:p-6 lg:p-8 flex flex-col gap-5">
        <header className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white">Opening Repertoire</h1>
            <p className="text-xs sm:text-sm text-[#9e9b94] mt-1">
              Derived from {summary.totalAnalyzed} loaded {summary.totalAnalyzed === 1 ? "game" : "games"}
              {summary.earliestMs && summary.latestMs
                ? ` (${new Date(summary.earliestMs).toLocaleDateString()} – ${new Date(summary.latestMs).toLocaleDateString()})`
                : ""}. Performance highlights require ≥{MIN_OPENING_SAMPLE} games.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <select
              aria-label="Filter game source"
              value={sourceFilter}
              onChange={(e) => {
                setSourceFilter(e.target.value as "all" | "chesscom" | "bot");
                setSelectedOpening(null);
              }}
              className="rounded-xl border border-[#363430] bg-[#1b1a17] px-3 py-2 text-xs font-semibold text-white"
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
              className="rounded-xl border border-[#363430] bg-[#1b1a17] px-3 py-2 text-xs font-semibold text-white capitalize"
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
              className="rounded-xl border border-[#363430] bg-[#1b1a17] px-3 py-2 text-xs font-semibold text-white"
            >
              <option value="all">All Loaded Games</option>
              <option value="30d">Last 30 Days</option>
              <option value="7d">Last 7 Days</option>
            </select>
          </div>
        </header>

        {openError && (
          <div role="alert" className="rounded-xl border border-red-500/30 bg-red-950/30 px-4 py-3 text-sm text-red-200">
            {openError}
          </div>
        )}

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
              className={`px-4 py-2 rounded-lg text-xs font-bold capitalize transition-colors ${
                colorTab === color ? "bg-[#81b64c] text-white" : "text-[#b9b6af] hover:text-white"
              }`}
            >
              As {color} ({color === "white" ? summary.white.totalGames : summary.black.totalGames})
            </button>
          ))}
        </div>

        {/* Highlights row */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {[
            { label: "Most Played", item: activeRepertoire.mostFrequent, tone: "text-white" },
            { label: `Best (≥${MIN_OPENING_SAMPLE} games)`, item: activeRepertoire.bestPerforming, tone: "text-[#a5ce76]" },
            { label: `Needs Work (≥${MIN_OPENING_SAMPLE} games)`, item: activeRepertoire.weakestPerforming, tone: "text-[#e07871]" },
          ].map(({ label, item, tone }) => (
            <div key={label} className="rounded-2xl border border-[#363430] bg-[#262522] p-4">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#9e9b94]">{label}</p>
              {item ? (
                <>
                  <p className={`text-sm font-bold mt-1.5 truncate ${tone}`} title={item.name}>
                    {item.eco ? `${item.eco} · ` : ""}{item.name}
                  </p>
                  <p className="text-xs text-[#b9b6af] mt-1 tabular-nums">
                    {item.winRate}% win rate · {item.games} {item.games === 1 ? "game" : "games"}
                  </p>
                </>
              ) : (
                <p className="text-xs text-[#7d7a73] mt-2">Not enough games yet</p>
              )}
            </div>
          ))}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1.3fr)_minmax(280px,1fr)] gap-4 items-start">
          {/* Opening List */}
          <div className="rounded-2xl border border-[#363430] bg-[#262522] overflow-hidden">
            {activeRepertoire.entries.length === 0 ? (
              <div className="p-8 text-center text-sm text-[#9e9b94]">
                No {colorTab} games match the current filter.
              </div>
            ) : (
              <div className="divide-y divide-[#363430]">
                {activeRepertoire.entries.map((entry) => {
                  const selected = selectedOpening?.key === entry.key;
                  return (
                    <button
                      key={entry.key}
                      type="button"
                      onClick={() => setSelectedOpening(entry)}
                      className={`w-full text-left p-3.5 sm:p-4 flex items-center justify-between gap-3 transition-colors ${
                        selected ? "bg-[#313a29]" : "hover:bg-[#2c2a26]"
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          {entry.eco && (
                            <span className="shrink-0 font-mono text-[11px] font-bold px-1.5 py-0.5 rounded bg-[#1b1a17] text-[#a5ce76]">
                              {entry.eco}
                            </span>
                          )}
                          <span className={`text-sm font-semibold truncate ${entry.identified ? "text-white" : "text-[#9e9b94] italic"}`}>
                            {entry.name}
                          </span>
                        </div>
                        <div className="flex items-center gap-3 mt-1.5 text-xs text-[#a8a6a2] tabular-nums">
                          <span>{entry.games} {entry.games === 1 ? "game" : "games"}</span>
                          <span className="text-[#a5ce76]">{entry.wins}W</span>
                          <span>{entry.draws}D</span>
                          <span className="text-[#e07871]">{entry.losses}L</span>
                        </div>
                      </div>
                      <div className="text-right shrink-0">
                        <span className="text-base font-extrabold text-white tabular-nums">{entry.winRate}%</span>
                        <span className="block text-[10px] text-[#9e9b94]">Win rate</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Opening Detail View */}
          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-4 sm:p-5">
            {selectedOpening ? (
              <div className="flex flex-col gap-3">
                <div>
                  <h2 className="text-base font-bold text-white">
                    {selectedOpening.eco ? `${selectedOpening.eco} · ` : ""}{selectedOpening.name}
                  </h2>
                  <p className="text-xs text-[#9e9b94] mt-0.5">
                    {selectedOpening.games} {selectedOpening.games === 1 ? "game" : "games"} as {selectedOpening.color}
                  </p>
                </div>
                <div className="flex flex-col gap-2 max-h-[420px] overflow-y-auto pr-1">
                  {selectedOpening.sampleGames.map((g) => (
                    <button
                      key={g.uid}
                      type="button"
                      onClick={() => void handleOpenGame(g)}
                      className="text-left rounded-xl border border-[#363430] bg-[#1b1a17] hover:border-[#81b64c] p-3 flex items-center justify-between gap-2 transition-colors"
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-bold text-white truncate">
                          vs {g.opponentName} {g.opponentRating ? `(${g.opponentRating})` : ""}
                        </p>
                        <p className="text-[11px] text-[#9e9b94] mt-0.5">
                          {g.source === "bot" ? "Bot" : "Chess.com"} · {g.timeControlLabel} ·{" "}
                          {g.playedAtMs ? new Date(g.playedAtMs).toLocaleDateString() : "—"}
                        </p>
                      </div>
                      <span
                        className={`text-xs font-bold capitalize px-2 py-0.5 rounded ${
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
            ) : (
              <div className="py-12 text-center text-xs text-[#9e9b94]">
                Select an opening on the left to view its games and open full analysis.
              </div>
            )}
          </div>
        </div>
      </div>
    </NavigationShell>
  );
}
