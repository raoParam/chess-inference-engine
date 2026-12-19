"use client";

import { useEffect, useMemo, useState } from "react";
import { useChessCom } from "@/lib/ChessComContext";
import { getChessComPlayerStats, type ChessComPlayerStats, type ChessTimeClass, type ChessComGame } from "@/lib/api";

const MODES: ChessTimeClass[] = ["bullet", "blitz", "rapid", "daily"];
const PANEL = "rounded-2xl border border-[#363430] bg-[#262522] p-4 sm:p-6";
const COLORS = ["#81b64c", "#a9a7a0", "#e07871"];
type RecordStats = { win: number; draw: number; loss: number };
type RatingPoint = { date: number; rating: number };

function countResults(games: ChessComGame[]): RecordStats {
  return games.reduce((record, game) => {
    if (game.player_result !== "unknown") record[game.player_result]++;
    return record;
  }, { win: 0, draw: 0, loss: 0 });
}

function gameCount(record: RecordStats) {
  return record.win + record.draw + record.loss;
}

function winRate(record: RecordStats) {
  return gameCount(record) ? `${Math.round(record.win / gameCount(record) * 100)}%` : "—";
}

function OutcomeBar({ record }: { record: RecordStats }) {
  const total = gameCount(record);
  const outcomes = [
    { label: "Wins", count: record.win },
    { label: "Draws", count: record.draw },
    { label: "Losses", count: record.loss },
  ];
  return (
    <div className="space-y-3">
      <div className="flex h-3 overflow-hidden rounded-full bg-[#363430]" aria-hidden="true">
        {outcomes.map(({ label, count }, index) => (
          <div key={label} style={{ width: total ? `${count / total * 100}%` : "0%", backgroundColor: COLORS[index] }} />
        ))}
      </div>
      <div className="grid grid-cols-3 gap-2 text-xs text-[#b9b6af]">
        {outcomes.map(({ label, count }, index) => (
          <div key={label}>
            <span className="inline-block size-2 rounded-full mr-1.5" style={{ backgroundColor: COLORS[index] }} />
            {label}
            <div className="mt-1 text-sm font-bold text-white tabular-nums">{count.toLocaleString()} <span className="text-xs font-normal text-[#aaa]">({total ? Math.round(count / total * 100) : 0}%)</span></div>
          </div>
        ))}
      </div>
    </div>
  );
}

function RatingChart({ points }: { points: RatingPoint[] }) {
  if (!points.length) return <div className="grid min-h-36 place-items-center text-sm text-[#aaa] text-center">No rated games for this time control in the selected month.</div>;
  const ratings = points.map(point => point.rating);
  const minimum = Math.floor((Math.min(...ratings) - 10) / 25) * 25;
  const maximum = Math.ceil((Math.max(...ratings) + 10) / 25) * 25;
  const start = points[0].date;
  const end = points[points.length - 1].date;
  const x = (date: number) => 48 + (end === start ? 246 : (date - start) / (end - start) * 492);
  const y = (rating: number) => 16 + (maximum - rating) / (maximum - minimum) * 136;
  const coordinates = points.map(point => `${x(point.date)},${y(point.rating)}`).join(" ");
  const dateLabel = (date: number) => new Date(date * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  const last = points[points.length - 1];
  return (
    <svg viewBox="0 0 552 184" className="w-full overflow-visible" role="img" aria-label={`Rating history from ${points[0].rating} to ${last.rating}, ${points.length} rated games`}>
      {[maximum, Math.round((minimum + maximum) / 2), minimum].map(rating => (
        <g key={rating}>
          <line x1="48" x2="540" y1={y(rating)} y2={y(rating)} stroke="#484541" strokeDasharray="4 5" />
          <text x="40" y={y(rating) + 4} textAnchor="end" fontSize="15" fill="#b9b6af">{rating}</text>
        </g>
      ))}
      {points.length > 1 && <>
        <polygon points={`${x(start)},152 ${coordinates} ${x(end)},152`} fill="#81b64c" opacity=".10" />
        <polyline points={coordinates} fill="none" stroke="#a5ce76" strokeWidth="2.5" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
      </>}
      {points.map((point, index) => (
        <circle key={index} cx={x(point.date)} cy={y(point.rating)} r={points.length > 100 ? 1.5 : 3} fill="#a5ce76">
          <title>{dateLabel(point.date)} · {point.rating}</title>
        </circle>
      ))}
      <text x="48" y="177" fontSize="15" fill="#b9b6af">{dateLabel(start)}</text>
      {end !== start && <text x="540" y="177" textAnchor="end" fontSize="15" fill="#b9b6af">{dateLabel(end)}</text>}
    </svg>
  );
}

export default function ProfileStatistics({ username }: { username: string }) {
  const { profile, games, selectedYear, selectedMonth, sync, isSyncing } = useChessCom();
  const [mode, setMode] = useState<ChessTimeClass>("rapid");
  const [stats, setStats] = useState<ChessComPlayerStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (isSyncing) return;
    let cancelled = false;
    getChessComPlayerStats(username).then(data => {
      if (!cancelled) {
        setStats(data);
        setError(null);
      }
    }).catch((err: Error) => {
      if (!cancelled) setError(err.message);
    });
    return () => { cancelled = true; };
  }, [username, attempt, isSyncing]);

  const now = new Date();
  const year = selectedYear ?? now.getUTCFullYear();
  const month = selectedMonth ?? now.getUTCMonth() + 1;
  const monthValue = `${year}-${String(month).padStart(2, "0")}`;
  const standardGames = useMemo(() => games.filter(game => game.rated && game.player_result !== "unknown" &&
    (!game.rules || game.rules === "chess") && game.time_class && MODES.includes(game.time_class as ChessTimeClass)), [games]);
  const selectedGames = useMemo(() => standardGames.filter(game => game.time_class === mode), [standardGames, mode]);
  const monthlyRecord = countResults(selectedGames);
  const lifetimeRecord = stats?.[mode]?.record;
  const points = useMemo(() => selectedGames.flatMap(game => {
    const color = game.player_color;
    const rating = color ? game[color].rating : undefined;
    return typeof rating === "number" && game.end_time ? [{ rating, date: game.end_time }] : [];
  }).sort((a, b) => a.date - b.date), [selectedGames]);
  const change = points.length > 1 ? points[points.length - 1].rating - points[0].rating : null;
  const totalRecord = stats ? MODES.reduce((total, key) => {
    const record = stats[key]?.record;
    if (record) {
      total.win += record.win;
      total.draw += record.draw;
      total.loss += record.loss;
    }
    return total;
  }, { win: 0, draw: 0, loss: 0 }) : null;
  const opponents = selectedGames.flatMap(game => {
    const rating = game.player_color === "white" ? game.black.rating : game.player_color === "black" ? game.white.rating : undefined;
    return typeof rating === "number" ? [rating] : [];
  });

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-xl font-bold text-white">Your statistics</h2>
        <span className="text-xs text-[#aaa]">Rated games</span>
      </div>
      {totalRecord && (
        <div className={PANEL}>
          <div className="grid grid-cols-2 gap-4 mb-5">
            <div><p className="text-xs text-[#aaa]">Lifetime games</p><p className="text-3xl font-bold text-white tabular-nums">{gameCount(totalRecord).toLocaleString()}</p></div>
            <div><p className="text-xs text-[#aaa]">Lifetime win rate</p><p className="text-3xl font-bold text-[#a5ce76] tabular-nums">{winRate(totalRecord)}</p></div>
          </div>
          <OutcomeBar record={totalRecord} />
        </div>
      )}
      {!stats && !error && <p role="status" className="text-sm text-[#aaa]">Loading lifetime statistics…</p>}
      {error && <div role="status" className="text-sm text-[#e0b9a5]">Lifetime statistics unavailable. <button type="button" className="underline font-semibold" onClick={() => setAttempt(value => value + 1)}>Retry</button></div>}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {MODES.map(key => (
          <button type="button" key={key} aria-pressed={mode === key} onClick={() => setMode(key)}
            className={`text-left rounded-xl border p-3 transition-colors ${mode === key ? "border-[#81b64c] bg-[#34492a]" : "border-[#363430] bg-[#262522] hover:border-[#69665d]"}`}>
            <span className="capitalize text-xs text-[#d1cec7]">{key}</span>
            <span className="block font-bold text-xl text-white tabular-nums">{stats?.[key]?.last?.rating ?? "—"}</span>
            <span className="text-xs text-[#b9b6af]">{stats?.[key]?.record ? `${gameCount(stats[key].record!).toLocaleString()} games` : "Rating unavailable"}</span>
          </button>
        ))}
      </div>
      <div className={PANEL}>
        <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
          <div>
            <h3 className="font-bold capitalize text-white">{mode} rating history</h3>
            <p className="text-xs mt-1 text-[#aaa]">Ratings from each rated game in this month</p>
          </div>
          <input type="month" aria-label="Rating history month" value={monthValue} disabled={isSyncing}
            min={profile?.joined ? new Date(profile.joined * 1000).toISOString().slice(0, 7) : "2005-01"}
            max={now.toISOString().slice(0, 7)}
            onChange={event => {
              const [y, m] = event.target.value.split("-").map(Number);
              if (y && m) void sync(y, m);
            }}
            className="rounded-lg border border-[#484541] bg-[#1b1a17] px-3 py-2 text-sm text-white [color-scheme:dark]" />
        </div>
        <div className="flex flex-wrap gap-x-6 gap-y-2 mb-3">
          <div><p className="text-xs text-[#aaa]">Last rating this month</p><p className="font-bold text-xl text-white">{points.at(-1)?.rating ?? "—"}</p></div>
          <div><p className="text-xs text-[#aaa]">Change across games</p><p className={`font-bold text-xl ${change !== null && change < 0 ? "text-[#e07871]" : "text-[#a5ce76]"}`}>{change === null ? "—" : change > 0 ? `+${change}` : change}</p></div>
          <div><p className="text-xs text-[#aaa]">Lifetime peak</p><p className="font-bold text-xl text-white">{stats?.[mode]?.best?.rating ?? "—"}</p></div>
        </div>
        {isSyncing ? <div className="min-h-36 grid place-items-center text-sm text-[#aaa]" role="status">Loading games…</div> : <RatingChart points={points} />}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className={PANEL}>
          <h3 className="font-bold text-white capitalize">{mode} lifetime record</h3>
          {lifetimeRecord ? <><p className="text-2xl font-bold text-[#a5ce76] my-3">{winRate(lifetimeRecord)} <span className="text-xs text-[#aaa] font-normal">win rate</span></p><OutcomeBar record={lifetimeRecord} /></> : <p className="text-sm mt-3 text-[#aaa]">No lifetime record available.</p>}
        </div>
        <div className={PANEL}>
          <h3 className="font-bold text-white capitalize">{mode} monthly record</h3>
          <p className="text-2xl font-bold text-[#a5ce76] my-3">{winRate(monthlyRecord)} <span className="text-xs text-[#aaa] font-normal">win rate · {gameCount(monthlyRecord)} games</span></p>
          <OutcomeBar record={monthlyRecord} />
        </div>
      </div>
      <div className={`${PANEL} grid grid-cols-3 gap-3`} aria-label="Monthly statistics by color and opponent rating">
        <div><p className="text-xs text-[#aaa]">White win rate</p><p className="text-xl font-bold text-white mt-1">{winRate(countResults(selectedGames.filter(game => game.player_color === "white")))}</p></div>
        <div><p className="text-xs text-[#aaa]">Black win rate</p><p className="text-xl font-bold text-white mt-1">{winRate(countResults(selectedGames.filter(game => game.player_color === "black")))}</p></div>
        <div><p className="text-xs text-[#aaa]">Avg. opponent rating</p><p className="text-xl font-bold text-white mt-1">{opponents.length ? Math.round(opponents.reduce((sum, rating) => sum + rating, 0) / opponents.length) : "—"}</p></div>
      </div>
    </section>
  );
}
