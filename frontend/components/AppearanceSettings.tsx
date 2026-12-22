"use client";

import { BOARD_THEMES, PIECE_THEMES, useChessTheme, type BoardTheme, type PieceTheme } from "@/lib/ChessThemeContext";
import { pieceAsset } from "@/lib/pieces/ChessPieceSvg";
import { useEngineSettings } from "@/lib/hooks/useEngineSettings";

export default function AppearanceSettings() {
  const { boardTheme, pieceTheme, setBoardTheme, setPieceTheme } = useChessTheme();
  const { loaderAnimation, setLoaderAnimation } = useEngineSettings();

  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-sm font-semibold text-white">Appearance</h2>
      <div className="grid grid-cols-2 gap-2" role="group" aria-label="Board themes">
        {(Object.keys(BOARD_THEMES) as BoardTheme[]).map(key => {
          const theme = BOARD_THEMES[key];
          return (
            <button key={key} type="button" aria-pressed={boardTheme === key} onClick={() => setBoardTheme(key)}
              className={`min-h-[48px] flex items-center gap-2 rounded-lg border p-2.5 text-xs font-medium text-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${boardTheme === key ? "border-[#a5ce76] bg-[#263321]" : "border-[#343434] bg-[#191919] hover:border-[#666]"}`}>
              <span className="grid grid-cols-2 size-9 rounded overflow-hidden shrink-0" aria-hidden="true">
                {[theme.light, theme.dark, theme.dark, theme.light].map((color, i) => <span key={i} style={{ backgroundColor: color }} />)}
              </span>
              {theme.label}
            </button>
          );
        })}
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2" role="group" aria-label="Piece themes">
        {(Object.keys(PIECE_THEMES) as PieceTheme[]).map(key => (
          <button key={key} type="button" aria-pressed={pieceTheme === key} onClick={() => setPieceTheme(key)}
            className={`min-h-[48px] rounded-lg border p-2.5 text-xs font-medium text-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${pieceTheme === key ? "border-[#a5ce76] bg-[#263321]" : "border-[#343434] bg-[#191919] hover:border-[#666]"}`}>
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
      <div className="pt-2 border-t border-[#343434] flex flex-col gap-2" role="group" aria-label="Move classification animation">
        <h3 className="text-xs font-semibold text-[#b9b6af]">Move classification animation</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
          {[
            { id: "flipping" as const, title: "Flipping move classes", desc: "Cycles through move badges while evaluating" },
            { id: "simple" as const, title: "Simple loader", desc: "Classic spinning ring indicator" },
          ].map(option => {
            const selected = loaderAnimation === option.id;
            return (
              <button
                key={option.id}
                type="button"
                aria-pressed={selected}
                onClick={() => setLoaderAnimation(option.id)}
                className={`min-h-[48px] text-left rounded-lg border p-2.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                  selected ? "border-[#a5ce76] bg-[#263321]" : "border-[#343434] bg-[#191919] hover:border-[#666]"
                }`}
              >
                <div className="text-xs font-semibold text-white">{option.title}</div>
                <div className="text-[11px] text-[#a8a6a2] mt-0.5">{option.desc}</div>
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
