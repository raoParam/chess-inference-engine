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
const ARCHIVE_KEY = "chesslysis_chesscom_archive";
const ACCOUNTS_KEY = "chesslysis_chesscom_accounts";

export interface SavedChessComAccount {
  username: string;
  name?: string | null;
  avatar?: string | null;
  profile?: ChessComProfile | null;
  lastSyncedAt?: number | null;
}

function readSavedAccounts(): SavedChessComAccount[] {
  try {
    const raw = JSON.parse(localStorage.getItem(ACCOUNTS_KEY) || "[]");
    if (!Array.isArray(raw)) return [];
    return raw.filter((item): item is SavedChessComAccount => Boolean(item && typeof item.username === "string" && item.username.trim()));
  } catch {
    return [];
  }
}

function writeSavedAccounts(accounts: SavedChessComAccount[]) {
  try {
    localStorage.setItem(ACCOUNTS_KEY, JSON.stringify(accounts));
  } catch {}
}

function upsertAccount(accounts: SavedChessComAccount[], entry: SavedChessComAccount): SavedChessComAccount[] {
  const key = entry.username.toLowerCase();
  const filtered = accounts.filter((a) => a.username.toLowerCase() !== key);
  return [entry, ...filtered];
}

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
  savedAccounts: SavedChessComAccount[];
  isRestoring: boolean;
  isSyncing: boolean;
  error: string | null;
  selectedYear: number | null;
  selectedMonth: number | null;
  lastSyncedAt: number | null;
  statistics: { wins: number; losses: number; draws: number; winRate: number | null };
  connect: (username: string) => Promise<void>;
  switchAccount: (username: string) => Promise<void>;
  removeAccount: (username: string) => void;
  sync: (year?: number, month?: number) => Promise<void>;
  disconnect: () => void;
}

const ChessComContext = createContext<ChessComState | null>(null);

export function ChessComProvider({ children }: { children: React.ReactNode }) {
  const [profile, setProfile] = useState<ChessComProfile | null>(null);
  const [username, setUsername] = useState<string | null>(null);
  const [games, setGames] = useState<ChessComGame[]>([]);
  const [savedAccounts, setSavedAccounts] = useState<SavedChessComAccount[]>([]);
  const [isRestoring, setIsRestoring] = useState(true);
  const [isSyncing, setIsSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedYear, setSelectedYear] = useState<number | null>(null);
  const [selectedMonth, setSelectedMonth] = useState<number | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<number | null>(null);
  const [statistics, setStatistics] = useState({ wins: 0, losses: 0, draws: 0, winRate: null as number | null });
  const restoreAttempted = useRef(false);
  const requestId = useRef(0);

  const applyArchive = useCallback((result: Awaited<ReturnType<typeof syncChessComGames>>) => {
    const ownerKey = result.profile.username.toLowerCase();
    const next = Array.from(new Map(
      result.games
        .filter(isCanonicalGame)
        .filter((game) => game.white.username.toLowerCase() === ownerKey || game.black.username.toLowerCase() === ownerKey)
        .map((game) => [game.uuid, game])
    ).values()).sort((a, b) => (b.end_time || 0) - (a.end_time || 0));
    setProfile(result.profile);
    setGames(next);
    setSelectedYear(result.year ?? null);
    setSelectedMonth(result.month ?? null);
    const syncedNow = Date.now();
    setLastSyncedAt(syncedNow);
    setStatistics({
      wins: result.stats.wins,
      losses: result.stats.losses,
      draws: result.stats.draws,
      winRate: result.stats.win_rate ?? null,
    });
    setSavedAccounts((prev) => {
      const nextAccounts = upsertAccount(prev, {
        username: result.profile.username,
        name: result.profile.name ?? null,
        avatar: result.profile.avatar ?? null,
        profile: result.profile,
        lastSyncedAt: syncedNow,
      });
      writeSavedAccounts(nextAccounts);
      return nextAccounts;
    });
    try {
      localStorage.setItem(PROFILE_KEY, JSON.stringify(result.profile));
      localStorage.setItem(GAMES_KEY, JSON.stringify(next.map((game) => ({ ...game, pgn: undefined }))));
      localStorage.setItem(ARCHIVE_KEY, JSON.stringify({ year: result.year, month: result.month, lastSyncedAt: syncedNow }));
    } catch {}
  }, []);

  useEffect(() => {
    if (restoreAttempted.current) return;
    restoreAttempted.current = true;
    const id = ++requestId.current;
    async function restore() {
      try {
        let accounts = readSavedAccounts();
        const savedUsername = localStorage.getItem(USERNAME_KEY);
        const savedProfileRaw = localStorage.getItem(PROFILE_KEY);
        const savedProfile = savedProfileRaw ? (JSON.parse(savedProfileRaw) as ChessComProfile) : null;
        if (savedUsername && !accounts.some((a) => a.username.toLowerCase() === savedUsername.toLowerCase())) {
          accounts = upsertAccount(accounts, {
            username: savedUsername,
            name: savedProfile?.name ?? null,
            avatar: savedProfile?.avatar ?? null,
            profile: savedProfile,
          });
          writeSavedAccounts(accounts);
        }
        setSavedAccounts(accounts);
        if (!savedUsername) return;
        const savedGames = localStorage.getItem(GAMES_KEY);
        const archive = JSON.parse(localStorage.getItem(ARCHIVE_KEY) || "{}");
        setUsername(savedUsername);
        if (savedProfile) setProfile(savedProfile);
        if (savedGames && archive.year && archive.month) {
          const cached = JSON.parse(savedGames);
          if (Array.isArray(cached)) setGames(cached.filter(isCanonicalGame));
          setSelectedYear(archive.year);
          setSelectedMonth(archive.month);
          if (typeof archive.lastSyncedAt === "number") setLastSyncedAt(archive.lastSyncedAt);
        }
        setIsSyncing(true);
        setIsRestoring(false);
        const result = await syncChessComGames(savedUsername, null, archive.year, archive.month);
        if (id === requestId.current) applyArchive(result);
      } catch (err) {
        if (id === requestId.current) setError(err instanceof Error ? err.message : "Could not restore saved games.");
      } finally {
        if (id === requestId.current) {
          setIsRestoring(false);
          setIsSyncing(false);
        }
      }
    }
    void restore();
  }, [applyArchive]);

  const sync = useCallback(async (year?: number, month?: number) => {
    if (!username) return;
    const id = ++requestId.current;
    setIsSyncing(true);
    setError(null);
    try {
      const result = await syncChessComGames(username, null, year ?? selectedYear ?? undefined, month ?? selectedMonth ?? undefined, true);
      if (id === requestId.current) applyArchive(result);
    } catch (err) {
      if (id === requestId.current) setError(err instanceof Error ? err.message : "Could not synchronize games.");
    } finally {
      if (id === requestId.current) setIsSyncing(false);
    }
  }, [username, selectedYear, selectedMonth, applyArchive]);

  const connect = useCallback(async (rawUsername: string) => {
    const id = ++requestId.current;
    setIsSyncing(true);
    setError(null);
    try {
      const profileResult = await validateChessComProfile(rawUsername);
      const result = await syncChessComGames(profileResult.username);
      if (id !== requestId.current) return;
      setUsername(profileResult.username);
      try {
        localStorage.setItem(USERNAME_KEY, profileResult.username);
      } catch {}
      applyArchive(result);
    } catch (err) {
      if (id === requestId.current) setError(err instanceof Error ? err.message : "Could not connect this Chess.com profile.");
      throw err;
    } finally {
      if (id === requestId.current) setIsSyncing(false);
    }
  }, [applyArchive]);

  const switchAccount = useCallback(async (targetUsername: string) => {
    const clean = targetUsername.trim();
    if (!clean) return;
    const existing = savedAccounts.find((a) => a.username.toLowerCase() === clean.toLowerCase());
    const id = ++requestId.current;
    setIsSyncing(true);
    setError(null);
    setUsername(existing?.username ?? clean);
    setProfile(existing?.profile ?? null);
    setGames([]);
    setSelectedYear(null);
    setSelectedMonth(null);
    setLastSyncedAt(existing?.lastSyncedAt ?? null);
    try {
      localStorage.setItem(USERNAME_KEY, existing?.username ?? clean);
    } catch {}
    try {
      const result = await syncChessComGames(existing?.username ?? clean);
      if (id !== requestId.current) return;
      setUsername(result.profile.username);
      try {
        localStorage.setItem(USERNAME_KEY, result.profile.username);
      } catch {}
      applyArchive(result);
    } catch (err) {
      if (id === requestId.current) setError(err instanceof Error ? err.message : "Could not switch Chess.com account.");
      throw err;
    } finally {
      if (id === requestId.current) setIsSyncing(false);
    }
  }, [savedAccounts, applyArchive]);

  const removeAccount = useCallback((targetUsername: string) => {
    const key = targetUsername.trim().toLowerCase();
    setSavedAccounts((prev) => {
      const next = prev.filter((a) => a.username.toLowerCase() !== key);
      writeSavedAccounts(next);
      return next;
    });
    if (username && username.toLowerCase() === key) {
      const fallback = savedAccounts.find((a) => a.username.toLowerCase() !== key);
      if (fallback) {
        void switchAccount(fallback.username).catch(() => {});
      } else {
        requestId.current++;
        setIsSyncing(false);
        setProfile(null);
        setUsername(null);
        setGames([]);
        setError(null);
        setSelectedYear(null);
        setSelectedMonth(null);
        setLastSyncedAt(null);
        setStatistics({ wins: 0, losses: 0, draws: 0, winRate: null });
        try {
          localStorage.removeItem(USERNAME_KEY);
          localStorage.removeItem(PROFILE_KEY);
          localStorage.removeItem(GAMES_KEY);
          localStorage.removeItem(ARCHIVE_KEY);
        } catch {}
      }
    }
  }, [username, savedAccounts, switchAccount]);

  const disconnect = useCallback(() => {
    requestId.current++;
    setIsSyncing(false);
    setProfile(null);
    setUsername(null);
    setGames([]);
    setError(null);
    setSelectedYear(null);
    setSelectedMonth(null);
    setLastSyncedAt(null);
    setStatistics({ wins: 0, losses: 0, draws: 0, winRate: null });
    try {
      localStorage.removeItem(USERNAME_KEY);
      localStorage.removeItem(PROFILE_KEY);
      localStorage.removeItem(GAMES_KEY);
      localStorage.removeItem(ARCHIVE_KEY);
    } catch {}
  }, []);

  const value = useMemo(() => ({
    profile,
    username,
    games,
    savedAccounts,
    isRestoring,
    isSyncing,
    error,
    selectedYear,
    selectedMonth,
    lastSyncedAt,
    statistics,
    connect,
    switchAccount,
    removeAccount,
    sync,
    disconnect,
  }), [profile, username, games, savedAccounts, isRestoring, isSyncing, error, selectedYear, selectedMonth, lastSyncedAt, statistics, connect, switchAccount, removeAccount, sync, disconnect]);

  return <ChessComContext.Provider value={value}>{children}</ChessComContext.Provider>;
}

export function useChessCom(): ChessComState {
  const state = useContext(ChessComContext);
  if (!state) throw new Error("useChessCom must be used within ChessComProvider");
  return state;
}
