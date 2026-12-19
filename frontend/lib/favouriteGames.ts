"use client";

import { useMemo, useSyncExternalStore } from "react";

const KEY = "chesslysis_favourite_games";
const EVENT = "chesslysis:favourites";

export interface FavouriteGame {
  id: string;
  pgn: string;
  white: { username: string; rating?: string | number | null };
  black: { username: string; rating?: string | number | null };
  chessComGameUuid?: string;
  savedAt: number;
}

function snapshot() {
  try { return localStorage.getItem(KEY) || "[]"; } catch { return "[]"; }
}

function parse(value: string): FavouriteGame[] {
  try {
    const games = JSON.parse(value);
    return Array.isArray(games) ? games.filter(game => game?.id && game?.pgn) : [];
  } catch { return []; }
}

export function readFavouriteGames() {
  return parse(snapshot());
}

function subscribe(listener: () => void) {
  window.addEventListener("storage", listener);
  window.addEventListener(EVENT, listener);
  return () => {
    window.removeEventListener("storage", listener);
    window.removeEventListener(EVENT, listener);
  };
}

export function useFavouriteGames() {
  const value = useSyncExternalStore(subscribe, snapshot, () => "[]");
  return useMemo(() => parse(value), [value]);
}

export function updateFavourite(game: FavouriteGame, save: boolean) {
  const games = readFavouriteGames().filter(item => item.id !== game.id);
  localStorage.setItem(KEY, JSON.stringify(save ? [{ ...game, savedAt: Date.now() }, ...games] : games));
  window.dispatchEvent(new Event(EVENT));
}

export function favouritePgnId(pgn: string) {
  let hash = 2166136261;
  for (let index = 0; index < pgn.length; index++) {
    hash = Math.imul(hash ^ pgn.charCodeAt(index), 16777619);
  }
  return `pgn-favourite-${(hash >>> 0).toString(36)}`;
}
