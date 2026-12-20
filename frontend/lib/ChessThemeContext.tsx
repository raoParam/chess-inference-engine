"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export const BOARD_THEMES = {
  forest: { label: "Forest", light: "#e9edcf", dark: "#769653", background: "#0d100e", accent: "#a5ce76" },
  walnut: { label: "Walnut", light: "#efdab4", dark: "#a77956", background: "#16110f", accent: "#d4b184" },
  slate: { label: "Slate", light: "#e1e8ed", dark: "#688499", background: "#101419", accent: "#9dbed8" },
  graphite: { label: "Graphite", light: "#e1ded8", dark: "#777b80", background: "#101011", accent: "#b9babb" },
} as const;

export const PIECE_THEMES = {
  maestro: { label: "Maestro", directory: "maestro" },
  wood: { label: "Wood", directory: "wood" },
  glass: { label: "Glass", directory: "glass" },
  merida: { label: "Merida", directory: "merida" },
  staunty: { label: "Staunty", directory: "staunty" },
  sahne: { label: "Sahne", directory: "sahne" },
  chessnut: { label: "Chessnut", directory: "chessnut" },
  minimal: { label: "Minimal", directory: "" },
} as const;

export type BoardTheme = keyof typeof BOARD_THEMES;
export type PieceTheme = keyof typeof PIECE_THEMES;
type ThemeState = {
  boardTheme: BoardTheme;
  pieceTheme: PieceTheme;
  setBoardTheme: (theme: BoardTheme) => void;
  setPieceTheme: (theme: PieceTheme) => void;
};

const STORAGE_KEY = "chesslysis_appearance";
const ThemeContext = createContext<ThemeState>({
  boardTheme: "walnut", pieceTheme: "minimal", setBoardTheme: () => {}, setPieceTheme: () => {},
});

export function ChessThemeProvider({ children }: { children: ReactNode }) {
  const [boardTheme, setBoardTheme] = useState<BoardTheme>("walnut");
  const [pieceTheme, setPieceTheme] = useState<PieceTheme>("minimal");
  const [ready, setReady] = useState(false);

  useEffect(() => {
    try {
      const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      const legacyDefault = !stored.version && stored.boardTheme === "forest" && stored.pieceTheme === "sahne";
      if (!legacyDefault) {
        if (Object.hasOwn(BOARD_THEMES, stored.boardTheme)) setBoardTheme(stored.boardTheme);
        if (Object.hasOwn(PIECE_THEMES, stored.pieceTheme)) setPieceTheme(stored.pieceTheme);
      }
    } catch {}
    setReady(true);
  }, []);

  useEffect(() => {
    const theme = BOARD_THEMES[boardTheme];
    const root = document.documentElement;
    root.style.setProperty("--board-light", theme.light);
    root.style.setProperty("--board-dark", theme.dark);
    root.style.setProperty("--workspace-background", theme.background);
    root.style.setProperty("--workspace-accent", theme.accent);
    if (ready) {
      try { localStorage.setItem(STORAGE_KEY, JSON.stringify({ boardTheme, pieceTheme, version: 2 })); } catch {}
    }
  }, [boardTheme, pieceTheme, ready]);

  useEffect(() => {
    // Warm the complete set so a newly promoted piece can render immediately.
    const directory = PIECE_THEMES[pieceTheme].directory;
    for (const color of ["w", "b"]) {
      for (const piece of ["p", "n", "b", "r", "q", "k"]) {
        const image = new Image();
        image.src = `/pieces/${directory ? directory + "/" : ""}${color}${piece}.svg`;
        void image.decode().catch(() => {});
      }
    }
  }, [pieceTheme]);

  return <ThemeContext.Provider value={{ boardTheme, pieceTheme, setBoardTheme, setPieceTheme }}>{children}</ThemeContext.Provider>;
}

export function useChessTheme() {
  return useContext(ThemeContext);
}
