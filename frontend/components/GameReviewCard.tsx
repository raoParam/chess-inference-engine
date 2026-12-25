"use client";

import { useMemo, useState } from "react";
import { CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";
import { calculateGameReport, REPORT_COLORS, REPORT_GRADES, whiteWinChance } from "@/lib/gameReport";
import type { MoveAnalysis } from "@/lib/api";
import { PlayerAvatar, type AnalysisPlayer } from "./AnalysisWorkspace";
import { updateFavourite, useFavouriteGames, type FavouriteGame } from "@/lib/favouriteGames";
import FeedbackModal from "./FeedbackModal";

interface GameReviewCardProps {
  moves: MoveAnalysis[];
  fens: string[];
  white?: AnalysisPlayer;
  black?: AnalysisPlayer;
  favourite?: FavouriteGame;
  onShare?: () => void;
}

export default function GameReviewCard({ moves, fens, white, black, favourite, onShare }: GameReviewCardProps) {
  const report = useMemo(
    () => calculateGameReport(moves, fens, { white: white?.rating, black: black?.rating }),
    [moves, fens, white?.rating, black?.rating]
  );
  const favourites = useFavouriteGames();
  const saved = favourites.some(game => game.id === favourite?.id);
  const [saveError, setSaveError] = useState("");
  const assessed = report.white.assessed + report.black.assessed;
  const players = [{ color: "white" as const, player: white, stats: report.white }, { color: "black" as const, player: black, stats: report.black }];
  const x = (index: number) => 4 + ((index + 1) / Math.max(1, moves.length)) * 352;
  const y = (chance: number) => 80 - chance * 0.8;
  const points = report.evaluations.map(point => `${x(point.index)},${y(point.chance)}`);
  const initialY = report.evaluations[0]?.index === 0 ? y(whiteWinChance(moves[0].eval_before)) : 40;
  const chartPath = points.length ? `M 0,${initialY} L ${points.join(" L ")} L ${x(report.evaluations.at(-1)!.index)},80 L 0,80 Z` : "";

  return (
    <section className="game-review-card" aria-label="Game review">
      <div className="review-card-heading">
        <div><h2>Game review</h2><p>{assessed} of {moves.length} moves analyzed</p></div>
        <div className="flex items-center gap-1.5">
        {onShare && <button
          type="button" className="review-favourite" aria-label="Share game review or export PGN"
          title="Share game review or export PGN" onClick={onShare}>
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
          </svg>
          <span>Share</span>
        </button>}
        {favourite && <button
          type="button" className="review-favourite" aria-pressed={saved} aria-label={saved ? "Remove from favourites" : "Save to favourites"}
          title={saved ? "Remove from favourites" : "Save to favourites"} onClick={() => {
            try { updateFavourite(favourite, !saved); setSaveError(""); }
            catch { setSaveError("Could not update favourites."); }
          }}>
          <svg viewBox="0 0 24 24" width="22" height="22" fill={saved ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
            <path strokeLinejoin="round" d="M12 20.5 4.7 13.4C-1 7.7 7 1.5 12 7c5-5.5 13 .7 7.3 6.4Z" />
          </svg>
          <span>{saved ? "Saved" : "Save"}</span>
        </button>}
        </div>
      </div>
      {saveError && <p role="alert" className="text-sm text-red-300">{saveError}</p>}
      <div className="review-chart">
        <div className="review-chart-heading"><span>Game evaluation</span><span>White / Black</span></div>
        <svg viewBox="0 0 360 80" className="review-chart-plot" role="img" aria-label="White win chance over the game">
          <rect width="360" height="80" fill="#383630" rx="5" />
          <path d={chartPath} fill="#dbd9d0" />
          <line x1="0" y1="40" x2="360" y2="40" stroke="#908c83" strokeDasharray="3 4" />
          {report.evaluations.filter(point => ["BRILLIANT", "GREAT", "INACCURACY", "MISTAKE", "MISS", "BLUNDER"].includes(point.grade)).map(point => (
            <circle key={point.index} cx={x(point.index)} cy={y(point.chance)} r="3.3" fill={REPORT_COLORS[point.grade]}>
              <title>Move {point.index + 1}: {point.grade}</title>
            </circle>
          ))}
        </svg>
        {!points.length && <p className="text-xs text-[#b3afa5]">Evaluation will appear as moves are analyzed.</p>}
      </div>
      <div className="review-player-grid">
        {players.map(({ color, player, stats }) => (
          <div className="review-player-summary" key={color}>
            <div className="review-player-avatar"><PlayerAvatar color={color} player={player} /></div>
            <span className="review-player-name" title={player?.name}>{player?.name || (color === "white" ? "White" : "Black")}</span>
            <span className="review-player-color"><i data-color={color} /> {color === "white" ? "White" : "Black"}</span>
            <strong className="review-accuracy" title="Engine accuracy based on win-chance loss, excluding book moves">{stats.accuracy === null ? "—" : `${stats.accuracy.toFixed(1)}%`}</strong>
            <span className="text-xs text-[#a9a59c]">Accuracy</span>
          </div>
        ))}
      </div>
      <table className="review-counts">
        <thead><tr><th scope="col">Move quality</th><th scope="col">White</th><th scope="col">Black</th></tr></thead>
        <tbody>
          {REPORT_GRADES.map(grade => {
            const badge = CLASSIFICATION_CONFIG[grade];
            return <tr key={grade}>
              <th scope="row"><span className="review-grade-icon" style={{ backgroundColor: REPORT_COLORS[grade] }}>{badge.icon}</span>{badge.text}</th>
              {players.map(({ color, stats }) => <td key={color} style={{ color: REPORT_COLORS[grade] }}>
                {stats.assessed ? stats.counts[grade] || 0 : "—"}
              </td>)}
            </tr>;
          })}
        </tbody>
      </table>
      <div className="review-rating">
        <div>
          <h3>Estimated game rating</h3>
          <p>{players.some(({ stats }) => stats.accuracyScores.length < 5) ? "Approximate Elo · short sample" : "Approximate Elo from move accuracy"}</p>
        </div>
        {players.map(({ color, stats }) => <strong key={color} aria-label={`${color} estimated rating`}>{stats.rating ?? "—"}</strong>)}
      </div>
      <FeedbackModal trigger={moves.length > 0 && assessed === moves.length} context="game_review" />
    </section>
  );
}
