"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  getLearningStreakSummary,
  subscribeStreakUpdates,
  type LearningStreakSummary,
} from "@/lib/streak/learningStreak";

export default function LearningStreakCard({
  username,
  variant = "compact",
}: {
  username?: string | null;
  variant?: "compact" | "detailed";
}) {
  const [summary, setSummary] = useState<LearningStreakSummary | null>(null);

  useEffect(() => {
    let cancelled = false;
    const refresh = () => {
      void getLearningStreakSummary(username).then((data) => {
        if (!cancelled) setSummary(data);
      });
    };
    refresh();
    const unsub = subscribeStreakUpdates(() => refresh());
    return () => {
      cancelled = true;
      unsub();
    };
  }, [username]);

  if (!summary) {
    return (
      <div className="rounded-2xl border border-[#363430] bg-[#262522] p-4 animate-pulse h-28" />
    );
  }

  if (variant === "compact") {
    return (
      <div className="rounded-2xl border border-[#363430] bg-[#262522] p-4 flex flex-col justify-between gap-3">
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-[#9e9b94]">Learning Streak</p>
            <div className="flex items-baseline gap-2 mt-1">
              <span className="text-2xl font-extrabold text-white tabular-nums">
                {summary.currentStreak}
              </span>
              <span className="text-xs text-[#a8a6a2]">
                {summary.currentStreak === 1 ? "day" : "days"} · Best {summary.longestStreak}
              </span>
            </div>
          </div>
          <Link
            href="/profile#streak"
            className="text-xs font-bold text-[#81b64c] hover:text-[#a5ce76] shrink-0"
          >
            Calendar →
          </Link>
        </div>

        <div className="grid grid-cols-7 gap-1.5" aria-label="Last 7 days learning activity">
          {summary.last7Days.map((day) => (
            <div key={day.dateKey} className="flex flex-col items-center gap-1">
              <div
                title={`${day.dateKey}: ${day.count} ${day.count === 1 ? "activity" : "activities"}`}
                className={`w-full h-2.5 rounded-full transition-colors ${
                  day.active ? "bg-[#81b64c]" : "bg-[#363430]"
                }`}
              />
              <span className="text-[10px] text-[#9e9b94] font-medium">{day.label}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <section id="streak" className="rounded-2xl border border-[#363430] bg-[#262522] p-5 sm:p-6 flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-white">Learning Streak</h2>
          <p className="text-xs text-[#9e9b94] mt-0.5">
            Earned by completing bot games, game reviews, or solving daily puzzles unassisted.
          </p>
        </div>
        <div className="flex items-center gap-4">
          <div className="text-right">
            <p className="text-[11px] text-[#9e9b94]">Current</p>
            <p className="text-xl font-extrabold text-[#a5ce76] tabular-nums">{summary.currentStreak}d</p>
          </div>
          <div className="text-right">
            <p className="text-[11px] text-[#9e9b94]">Longest</p>
            <p className="text-xl font-extrabold text-white tabular-nums">{summary.longestStreak}d</p>
          </div>
          <div className="text-right">
            <p className="text-[11px] text-[#9e9b94]">Total</p>
            <p className="text-xl font-extrabold text-white tabular-nums">{summary.totalActivities}</p>
          </div>
        </div>
      </div>

      <div>
        <p className="text-xs font-semibold text-[#b9b6af] mb-2">Last 35 days</p>
        <div className="grid grid-cols-7 gap-1.5" aria-label="35-day activity calendar">
          {summary.last35Days.map((day) => {
            const intensity =
              day.count === 0
                ? "bg-[#1b1a17] border-[#363430]"
                : day.count === 1
                  ? "bg-[#81b64c]/45 border-[#81b64c]/60"
                  : "bg-[#81b64c] border-[#a5ce76]";
            return (
              <div
                key={day.dateKey}
                title={`${day.label} (${day.dateKey}): ${day.count} ${day.count === 1 ? "activity" : "activities"}`}
                className={`h-7 rounded-md border flex items-center justify-center text-[10px] font-mono ${intensity} ${
                  day.active ? "text-white font-bold" : "text-[#6f6c66]"
                }`}
              >
                {day.dateKey.slice(-2)}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
