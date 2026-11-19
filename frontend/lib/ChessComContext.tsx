"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import {
  syncChessComGames,
  validateChessComProfile,
  type ChessComGame,
  type ChessComProfile,
} from "@/lib/api";

const USERNAME_KEY = "chesslysis_chesscom_username";
const PROFILE_KEY = "chesslysis_chesscom_profile";
const GAMES_KEY = "chesslysis_chesscom_games";

function isCanonicalGame(game: unknown): game is ChessComGame {
  if (!game || typeof game !== "object") return false;
  const candidate = game as Partial<ChessComGame>;
  return Boolean(
    candidate.uuid &&
    candidate.white &&
    typeof candidate.white.username === "string" &&
    candidate.black &&
    typeof candidate.black.username === "string" &&
    ["win", "loss", "draw", "unknown"].includes(candidate.player_result || "")
  );
}

interface ChessComState {
  profile: ChessComProfile | null;
  username: string | null;
  games: ChessComGame[];
  isRestoring: boolean;
  isSyncing: boolean;
  error: string | null;
  selectedYear: number | null;
  selectedMonth: number | null;
  statistics: { wins: number; losses: number; draws: number; winRate: number | null };
  connect: (username: string) => Promise<void>;
  sync: (year?: number, month?: number) => Promise<void>;
  disconnect: () => void;
}

const ChessComContext = createContext<ChessComState | null>(null);

export function ChessComProvider({ children }: { children: React.ReactNode }) {
  const [profile, setProfile] = useState<ChessComProfile | null>(null);
  const [username, setUsername] = useState<string | null>(null);
  const [games, setGames] = useState<ChessComGame[]>([]);
  const [isRestoring, setIsRestoring] = useState(true);
  const [isSyncing, setIsSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedYear, setSelectedYear] = useState<number | null>(null);
  const [selectedMonth, setSelectedMonth] = useState<number | null>(null);
  const [statistics, setStatistics] = useState({ wins: 0, losses: 0, draws: 0, winRate: null as number | null });
  const restoreAttempted = useRef(false);

  useEffect(() => {
    if (restoreAttempted.current) return;
    restoreAttempted.current = true;
    try {
      const savedUsername = localStorage.getItem(USERNAME_KEY);
      const savedProfile = localStorage.getItem(PROFILE_KEY);
      const savedGames = localStorage.getItem(GAMES_KEY);
      if (savedUsername) {
        setUsername(savedUsername);
        if (savedProfile) setProfile(JSON.parse(savedProfile));
        if (savedGames) {
          const cached = JSON.parse(savedGames);
          if (Array.isArray(cached)) setGames(cached.filter(isCanonicalGame));
        }
        void syncChessComGames(savedUsername, 30)
          .then((result) => {
            setProfile(result.profile);
            setSelectedYear(result.year ?? null);
            setSelectedMonth(result.month ?? null);
            setStatistics({
              wins: result.stats.wins,
              losses: result.stats.losses,
              draws: result.stats.draws,
              winRate: result.stats.win_rate ?? null,
            });
            try {
              localStorage.setItem(PROFILE_KEY, JSON.stringify(result.profile));
            } catch {}
            const deduplicated = new Map<string, ChessComGame>();
            for (const game of result.games) {
              if (isCanonicalGame(game)) deduplicated.set(game.uuid, game);
            }
            const next = Array.from(deduplicated.values()).sort(
              (a, b) => (b.end_time || 0) - (a.end_time || 0)
            );
            setGames(next);
            try {
              localStorage.setItem(GAMES_KEY, JSON.stringify(next.map((game) => ({ ...game, pgn: undefined }))));
            } catch {}
          })
          .catch((restoreError) => {
            setError(restoreError instanceof Error ? restoreError.message : "Could not refresh saved Chess.com games.");
          });
      }
    } catch {
      setError("Saved Chess.com connection data could not be restored.");
    } finally {
      setIsRestoring(false);
    }
  }, []);

  const persistGames = useCallback((nextGames: ChessComGame[]) => {
    setGames(nextGames);
    try {
      const metadataOnly = nextGames.map((game) => ({ ...game, pgn: undefined }));
      localStorage.setItem(GAMES_KEY, JSON.stringify(metadataOnly));
    } catch {}
  }, []);

  const sync = useCallback(async (year?: number, month?: number) => {
    if (!username) return;
    setIsSyncing(true);
    setError(null);
    if (year !== undefined || month !== undefined) {
      setGames([]);
      setStatistics({ wins: 0, losses: 0, draws: 0, winRate: null });
      setSelectedYear(year ?? null);
      setSelectedMonth(month ?? null);
    }
    try {
      const result = await syncChessComGames(username, 30, year, month);
      setProfile(result.profile);
      setSelectedYear(result.year ?? year ?? null);
      setSelectedMonth(result.month ?? month ?? null);
      setStatistics({
        wins: result.stats.wins,
        losses: result.stats.losses,
        draws: result.stats.draws,
        winRate: result.stats.win_rate ?? null,
      });
      try {
        localStorage.setItem(PROFILE_KEY, JSON.stringify(result.profile));
      } catch {}
      const deduplicated = Array.from(new Map(
        result.games
          .filter(isCanonicalGame)
          .map((game) => [game.uuid, game])
      ).values()).sort(
        (a, b) => (b.end_time || 0) - (a.end_time || 0)
      );
      persistGames(deduplicated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not synchronize recent games.");
    } finally {
      setIsSyncing(false);
    }
  }, [username, persistGames]);

  const connect = useCallback(async (rawUsername: string) => {
    setIsSyncing(true);
    setError(null);
    try {
      const profileResult = await validateChessComProfile(rawUsername);
      const normalized = profileResult.username;
      setProfile(profileResult);
      setUsername(normalized);
      try {
        localStorage.setItem(USERNAME_KEY, normalized);
        localStorage.setItem(PROFILE_KEY, JSON.stringify(profileResult));
      } catch {}

      const result = await syncChessComGames(normalized, 30);
      setProfile(result.profile);
      setSelectedYear(result.year ?? null);
      setSelectedMonth(result.month ?? null);
      setStatistics({
        wins: result.stats.wins,
        losses: result.stats.losses,
        draws: result.stats.draws,
        winRate: result.stats.win_rate ?? null,
      });
      try {
        localStorage.setItem(PROFILE_KEY, JSON.stringify(result.profile));
      } catch {}
      const deduplicated = new Map<string, ChessComGame>();
      for (const game of result.games) {
        if (isCanonicalGame(game)) deduplicated.set(game.uuid, game);
      }
      persistGames(Array.from(deduplicated.values()).sort(
        (a, b) => (b.end_time || 0) - (a.end_time || 0)
      ));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not connect this Chess.com profile.");
      throw err;
    } finally {
      setIsSyncing(false);
    }
  }, [persistGames]);

  const disconnect = useCallback(() => {
    setProfile(null);
    setUsername(null);
    setGames([]);
    setError(null);
    setSelectedYear(null);
    setSelectedMonth(null);
    setStatistics({ wins: 0, losses: 0, draws: 0, winRate: null });
    try {
      localStorage.removeItem(USERNAME_KEY);
      localStorage.removeItem(PROFILE_KEY);
      localStorage.removeItem(GAMES_KEY);
    } catch {}
  }, []);

  const value = useMemo(() => ({
    profile,
    username,
    games,
    isRestoring,
    isSyncing,
    error,
    selectedYear,
    selectedMonth,
    statistics,
    connect,
    sync,
    disconnect,
  }), [profile, username, games, isRestoring, isSyncing, error, selectedYear, selectedMonth, statistics, connect, sync, disconnect]);

  return <ChessComContext.Provider value={value}>{children}</ChessComContext.Provider>;
}

export function useChessCom(): ChessComState {
  const state = useContext(ChessComContext);
  if (!state) throw new Error("useChessCom must be used within ChessComProvider");
  return state;
}
