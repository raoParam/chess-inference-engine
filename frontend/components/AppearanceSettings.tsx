"use client";

import { BOARD_THEMES, PIECE_THEMES, useChessTheme, type BoardTheme, type PieceTheme } from "@/lib/ChessThemeContext";
import { pieceAsset } from "@/lib/pieces/ChessPieceSvg";

export default function AppearanceSettings() {
  const { boardTheme, pieceTheme, setBoardTheme, setPieceTheme } = useChessTheme();

  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-sm font-semibold text-white">Appearance</h2>
      <div className="grid grid-cols-2 gap-2" aria-label="Board themes">
        {(Object.keys(BOARD_THEMES) as BoardTheme[]).map(key => {
          const theme = BOARD_THEMES[key];
          return (
            <button key={key} type="button" aria-pressed={boardTheme === key} onClick={() => setBoardTheme(key)}
              className={`flex items-center gap-2 rounded-lg border p-2 text-xs font-medium text-white ${boardTheme === key ? "border-[#a5ce76] bg-[#263321]" : "border-[#343434] bg-[#191919] hover:border-[#666]"}`}>
              <span className="grid grid-cols-2 size-9 rounded overflow-hidden shrink-0" aria-hidden="true">
                {[theme.light, theme.dark, theme.dark, theme.light].map((color, i) => <span key={i} style={{ backgroundColor: color }} />)}
              </span>
              {theme.label}
            </button>
          );
        })}
      </div>
      <div className="grid grid-cols-3 gap-2" aria-label="Piece themes">
        {(Object.keys(PIECE_THEMES) as PieceTheme[]).map(key => (
          <button key={key} type="button" aria-pressed={pieceTheme === key} onClick={() => setPieceTheme(key)}
            className={`rounded-lg border p-2 text-xs font-medium text-white ${pieceTheme === key ? "border-[#a5ce76] bg-[#263321]" : "border-[#343434] bg-[#191919] hover:border-[#666]"}`}>
            <span className="flex items-center justify-center gap-1 mb-1">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img className="size-8" src={pieceAsset("wn", key)} alt="" />
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img className="size-8" src={pieceAsset("bk", key)} alt="" />
            </span>
            {PIECE_THEMES[key].label}
          </button>
        ))}
      </div>
    </section>
  );
}
