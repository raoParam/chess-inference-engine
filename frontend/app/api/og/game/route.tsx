import { ImageResponse } from "next/og";
import { NextRequest } from "next/server";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { Chess } from "chess.js";
import {
  buildEvalGraphPolyline,
  decodeShareToken,
  hydrateShareGame,
} from "@/lib/shareGame";
import { REPORT_COLORS } from "@/lib/gameReport";

export const runtime = "nodejs";

const WIDTH = 1104;
const HEIGHT = 624;
const BOARD_SIZE = 624;
const SQ_SIZE = BOARD_SIZE / 8; // 78px exact integer

const FILES = ["a", "b", "c", "d", "e", "f", "g", "h"];
const RANKS = ["8", "7", "6", "5", "4", "3", "2", "1"];

const BADGE_GLYPH: Record<string, string> = {
  BRILLIANT: "!!",
  GREAT: "!",
  BOOK: "B",
  BEST: "★",
  EXCELLENT: "✓",
  GOOD: "✓",
  INACCURACY: "?!",
  MISTAKE: "?",
  MISS: "×",
  BLUNDER: "??",
};

const TINT_BY_GRADE: Record<string, string> = {
  BRILLIANT: "rgba(38, 194, 163, 0.58)",
  GREAT: "rgba(116, 155, 191, 0.58)",
  BEST: "rgba(129, 182, 76, 0.55)",
  EXCELLENT: "rgba(150, 188, 75, 0.55)",
  GOOD: "rgba(149, 183, 118, 0.52)",
  BOOK: "rgba(213, 164, 125, 0.55)",
  INACCURACY: "rgba(247, 198, 49, 0.55)",
  MISS: "rgba(255, 119, 105, 0.55)",
  MISTAKE: "rgba(230, 145, 44, 0.58)",
  BLUNDER: "rgba(250, 65, 45, 0.58)",
};

const DISPLAY_ROWS: Array<{ grade: string; label: string }> = [
  { grade: "BRILLIANT", label: "Brilliant" },
  { grade: "GREAT", label: "Great" },
  { grade: "BEST", label: "Best" },
  { grade: "INACCURACY", label: "Inaccuracy" },
  { grade: "MISTAKE", label: "Mistake" },
  { grade: "MISS", label: "Miss" },
  { grade: "BLUNDER", label: "Blunder" },
];

const pieceCache = new Map<string, string>();
const avatarCache = new Map<string, string | null>();

async function getPieceDataUrl(code: string): Promise<string> {
  const cached = pieceCache.get(code);
  if (cached) return cached;
  const svgPath = path.join(process.cwd(), "public", "pieces", `${code}.svg`);
  const svg = await readFile(svgPath);
  const dataUrl = `data:image/svg+xml;base64,${svg.toString("base64")}`;
  pieceCache.set(code, dataUrl);
  return dataUrl;
}

async function getLocalAvatarDataUrl(relativePath?: string | null): Promise<string | null> {
  if (!relativePath || !/^\/(avatars|bots)\/[a-zA-Z0-9._/-]+$/.test(relativePath)) return null;
  if (avatarCache.has(relativePath)) return avatarCache.get(relativePath) ?? null;
  try {
    const safePath = path.normalize(relativePath).replace(/^(\.\.(\/|\\|$))+/, "");
    const absPath = path.join(process.cwd(), "public", safePath);
    const data = await readFile(absPath);
    const ext = path.extname(absPath).toLowerCase();
    const mime =
      ext === ".png"
        ? "image/png"
        : ext === ".jpg" || ext === ".jpeg"
          ? "image/jpeg"
          : ext === ".webp"
            ? "image/webp"
            : ext === ".svg"
              ? "image/svg+xml"
              : null;
    if (!mime) {
      avatarCache.set(relativePath, null);
      return null;
    }
    const url = `data:${mime};base64,${data.toString("base64")}`;
    avatarCache.set(relativePath, url);
    return url;
  } catch {
    avatarCache.set(relativePath, null);
    return null;
  }
}

export async function GET(req: NextRequest) {
  const token = req.nextUrl.searchParams.get("d") || "";
  const payload = await decodeShareToken(token);
  const game = payload ? hydrateShareGame(payload) : null;

  if (!game || !game.featured) {
    return new ImageResponse(
      (
        <div
          style={{
            width: WIDTH,
            height: HEIGHT,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            background: "#21201d",
            color: "#eeeed2",
            fontFamily: "sans-serif",
          }}
        >
          <div style={{ fontSize: 48, fontWeight: 800, color: "#81b64c", display: "flex" }}>
            Chesslysis
          </div>
          <div style={{ fontSize: 24, marginTop: 14, color: "#c9c6be", display: "flex" }}>
            Chess Game Review &amp; Analysis
          </div>
        </div>
      ),
      { width: WIDTH, height: HEIGHT }
    );
  }

  const { featured, white, black, report, result, analysis } = game;
  const chess = new Chess(featured.fen);
  const board = chess.board();
  const inCheck = chess.isCheck();
  const turn = chess.turn();

  // Preload all needed piece SVGs + optional local avatars in parallel
  const pieceCodes = new Set<string>();
  for (const row of board) {
    for (const sq of row) {
      if (sq) pieceCodes.add(`${sq.color}${sq.type}`);
    }
  }
  pieceCodes.add("wp");
  pieceCodes.add("bp");

  const pieceUrls = new Map<string, string>();
  await Promise.all(
    Array.from(pieceCodes).map(async (code) => {
      pieceUrls.set(code, await getPieceDataUrl(code));
    })
  );

  const [whiteAvatarUrl, blackAvatarUrl] = await Promise.all([
    getLocalAvatarDataUrl(white.avatar),
    getLocalAvatarDataUrl(black.avatar),
  ]);

  const badgeColor = REPORT_COLORS[featured.classification] || "#81b64c";
  const badgeGlyph = BADGE_GLYPH[featured.classification] || "★";
  const moveTint = TINT_BY_GRADE[featured.classification] || "rgba(129, 182, 76, 0.55)";

  const whiteWon = result === "1-0";
  const blackWon = result === "0-1";

  const graphWidth = 424;
  const graphHeight = 68;
  const { areaPath, midY } = buildEvalGraphPolyline(analysis.moves, graphWidth, graphHeight);

  const whiteAcc = report.white.accuracy !== null ? report.white.accuracy.toFixed(1) : "—";
  const blackAcc = report.black.accuracy !== null ? report.black.accuracy.toFixed(1) : "—";
  const whiteEst = report.white.rating !== null ? String(report.white.rating) : "—";
  const blackEst = report.black.rating !== null ? String(report.black.rating) : "—";

  const badgeSquare = featured.to;
  const badgeFileIdx = badgeSquare ? FILES.indexOf(badgeSquare[0]) : -1;
  const badgeRankIdx = badgeSquare ? RANKS.indexOf(badgeSquare[1]) : -1;

  return new ImageResponse(
    (
      <div
        style={{
          width: WIDTH,
          height: HEIGHT,
          display: "flex",
          background: "#21201d",
          fontFamily: "sans-serif",
          overflow: "hidden",
        }}
      >
        {/* Left: Chessboard (624x624) */}
        <div
          style={{
            width: BOARD_SIZE,
            height: HEIGHT,
            display: "flex",
            flexDirection: "column",
            position: "relative",
            flexShrink: 0,
          }}
        >
          {board.map((row, rIdx) => (
            <div key={rIdx} style={{ display: "flex", width: BOARD_SIZE, height: SQ_SIZE }}>
              {row.map((sq, fIdx) => {
                const coord = `${FILES[fIdx]}${RANKS[rIdx]}`;
                const isLight = (rIdx + fIdx) % 2 === 0;
                const isFrom = coord === featured.from;
                const isTo = coord === featured.to;
                const isCheckedKing = inCheck && sq?.type === "k" && sq?.color === turn;
                const baseColor = isLight ? "#eeeed2" : "#779952";
                const pieceSrc = sq ? pieceUrls.get(`${sq.color}${sq.type}`) : undefined;

                return (
                  <div
                    key={coord}
                    style={{
                      width: SQ_SIZE,
                      height: SQ_SIZE,
                      background: baseColor,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      position: "relative",
                    }}
                  >
                    {(isFrom || isTo) && (
                      <div
                        style={{
                          position: "absolute",
                          top: 0,
                          left: 0,
                          right: 0,
                          bottom: 0,
                          background: moveTint,
                          display: "flex",
                        }}
                      />
                    )}
                    {isCheckedKing && (
                      <div
                        style={{
                          position: "absolute",
                          top: 0,
                          left: 0,
                          right: 0,
                          bottom: 0,
                          background:
                            "radial-gradient(circle, rgba(239,68,68,0.88) 0%, rgba(220,38,38,0.45) 55%, rgba(220,38,38,0) 85%)",
                          display: "flex",
                        }}
                      />
                    )}
                    {fIdx === 0 && (
                      <div
                        style={{
                          position: "absolute",
                          top: 3,
                          left: 4,
                          fontSize: 13,
                          fontWeight: 700,
                          color: isLight ? "#779952" : "#eeeed2",
                          display: "flex",
                        }}
                      >
                        {RANKS[rIdx]}
                      </div>
                    )}
                    {rIdx === 7 && (
                      <div
                        style={{
                          position: "absolute",
                          bottom: 2,
                          right: 4,
                          fontSize: 13,
                          fontWeight: 700,
                          color: isLight ? "#779952" : "#eeeed2",
                          display: "flex",
                        }}
                      >
                        {FILES[fIdx]}
                      </div>
                    )}
                    {pieceSrc && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={pieceSrc}
                        width={68}
                        height={68}
                        alt=""
                        style={{ position: "relative" }}
                      />
                    )}
                  </div>
                );
              })}
            </div>
          ))}

          {/* Classification badge on top-right corner of featured move's target square */}
          {badgeFileIdx >= 0 && badgeRankIdx >= 0 && (
            <div
              style={{
                position: "absolute",
                left: Math.min(BOARD_SIZE - 34, Math.max(2, (badgeFileIdx + 1) * SQ_SIZE - 22)),
                top: Math.max(2, badgeRankIdx * SQ_SIZE - 10),
                width: 32,
                height: 32,
                borderRadius: 16,
                background: badgeColor,
                border: "2.5px solid #ffffff",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                color: featured.classification === "INACCURACY" ? "#2d2409" : "#ffffff",
                fontSize: badgeGlyph.length > 1 ? 14 : 17,
                fontWeight: 900,
                boxShadow: "0 2px 6px rgba(0,0,0,0.45)",
              }}
            >
              {badgeGlyph}
            </div>
          )}
        </div>

        {/* Right: Analysis Report Panel (480x624) */}
        <div
          style={{
            width: WIDTH - BOARD_SIZE,
            height: HEIGHT,
            padding: "22px 28px 18px 28px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            background: "#21201d",
            color: "#eceae4",
          }}
        >
          {/* Eval graph */}
          <div
            style={{
              width: graphWidth,
              height: graphHeight,
              borderRadius: 10,
              overflow: "hidden",
              background: "#35332d",
              display: "flex",
              border: "1px solid #44423b",
            }}
          >
            <svg width={graphWidth} height={graphHeight} viewBox={`0 0 ${graphWidth} ${graphHeight}`}>
              <rect x="0" y="0" width={graphWidth} height={graphHeight} fill="#35332d" />
              <path d={areaPath} fill="#eceae4" />
              <line x1="0" y1={midY} x2={graphWidth} y2={midY} stroke="#8f8c82" strokeWidth="1.5" strokeDasharray="4 4" />
            </svg>
          </div>

          {/* Players row */}
          <div
            style={{
              display: "flex",
              alignItems: "flex-end",
              paddingLeft: 146,
              gap: 14,
              marginTop: 6,
            }}
          >
            {[
              { name: white.name || "White", avatar: whiteAvatarUrl, fallback: pieceUrls.get("wp"), winner: whiteWon },
              { name: black.name || "Black", avatar: blackAvatarUrl, fallback: pieceUrls.get("bp"), winner: blackWon },
            ].map((player, idx) => (
              <div
                key={idx}
                style={{
                  width: 132,
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  gap: 6,
                }}
              >
                <div
                  style={{
                    width: 66,
                    height: 66,
                    borderRadius: 14,
                    background: idx === 0 ? "#d9d7d0" : "#3a3832",
                    border: player.winner ? "4px solid #81b64c" : "2px solid #4b4942",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    overflow: "hidden",
                  }}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={player.avatar || player.fallback || ""}
                    width={player.avatar ? 66 : 48}
                    height={player.avatar ? 66 : 48}
                    alt=""
                    style={{ objectFit: "cover" }}
                  />
                </div>
                <div
                  style={{
                    fontSize: 15,
                    fontWeight: 700,
                    color: "#f4f2ec",
                    maxWidth: 130,
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    display: "flex",
                  }}
                >
                  {player.name.length > 14 ? `${player.name.slice(0, 13)}…` : player.name}
                </div>
              </div>
            ))}
          </div>

          {/* Accuracy & Game Rating pills */}
          <div style={{ display: "flex", flexDirection: "column", gap: 10, marginTop: 4 }}>
            <div style={{ display: "flex", alignItems: "center" }}>
              <div style={{ width: 146, fontSize: 16, fontWeight: 600, color: "#cfccc4", display: "flex" }}>
                Accuracy
              </div>
              <div style={{ display: "flex", gap: 14 }}>
                <div
                  style={{
                    width: 132,
                    height: 40,
                    borderRadius: 8,
                    background: "#f4f2ec",
                    color: "#1b1a17",
                    fontSize: 20,
                    fontWeight: 800,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {whiteAcc}
                </div>
                <div
                  style={{
                    width: 132,
                    height: 40,
                    borderRadius: 8,
                    background: "#11100e",
                    color: "#f4f2ec",
                    fontSize: 20,
                    fontWeight: 800,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    border: "1px solid #35332d",
                  }}
                >
                  {blackAcc}
                </div>
              </div>
            </div>

            <div style={{ display: "flex", alignItems: "center" }}>
              <div style={{ width: 146, fontSize: 16, fontWeight: 600, color: "#cfccc4", display: "flex" }}>
                Game Rating
              </div>
              <div style={{ display: "flex", gap: 14 }}>
                <div
                  style={{
                    width: 132,
                    height: 40,
                    borderRadius: 8,
                    background: "#f4f2ec",
                    color: "#1b1a17",
                    fontSize: 20,
                    fontWeight: 800,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {whiteEst}
                </div>
                <div
                  style={{
                    width: 132,
                    height: 40,
                    borderRadius: 8,
                    background: "#11100e",
                    color: "#f4f2ec",
                    fontSize: 20,
                    fontWeight: 800,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    border: "1px solid #35332d",
                  }}
                >
                  {blackEst}
                </div>
              </div>
            </div>
          </div>

          {/* Classification counts */}
          <div style={{ display: "flex", flexDirection: "column", gap: 7, marginTop: 6 }}>
            {DISPLAY_ROWS.map(({ grade, label }) => {
              const color = REPORT_COLORS[grade] || "#a8a6a2";
              const wCount = report.white.counts[grade] || 0;
              const bCount = report.black.counts[grade] || 0;
              const glyph = BADGE_GLYPH[grade] || "•";

              return (
                <div key={grade} style={{ display: "flex", alignItems: "center", height: 28 }}>
                  <div style={{ width: 146, fontSize: 16, fontWeight: 500, color: "#cfccc4", display: "flex" }}>
                    {label}
                  </div>
                  <div
                    style={{
                      width: 278,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                    }}
                  >
                    <div
                      style={{
                        width: 110,
                        display: "flex",
                        justifyContent: "center",
                        fontSize: 18,
                        fontWeight: 700,
                        color,
                      }}
                    >
                      {wCount}
                    </div>
                    <div
                      style={{
                        width: 26,
                        height: 26,
                        borderRadius: 13,
                        background: color,
                        color: grade === "INACCURACY" ? "#2d2409" : "#ffffff",
                        fontSize: glyph.length > 1 ? 12 : 14,
                        fontWeight: 900,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                      }}
                    >
                      {glyph}
                    </div>
                    <div
                      style={{
                        width: 110,
                        display: "flex",
                        justifyContent: "center",
                        fontSize: 18,
                        fontWeight: 700,
                        color,
                      }}
                    >
                      {bCount}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Branding footer */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              marginTop: 6,
              paddingTop: 8,
              borderTop: "1px solid #35332d",
            }}
          >
            <div style={{ fontSize: 13, color: "#9e9b94", display: "flex" }}>
              {featured.isBrilliant
                ? `Brilliant: ${featured.san}`
                : `Final move: ${featured.san}`}
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <div
                style={{
                  width: 12,
                  height: 12,
                  borderRadius: 6,
                  background: "#81b64c",
                  display: "flex",
                }}
              />
              <div style={{ fontSize: 20, fontWeight: 800, color: "#f4f2ec", display: "flex" }}>
                Chesslysis
              </div>
            </div>
          </div>
        </div>
      </div>
    ),
    {
      width: WIDTH,
      height: HEIGHT,
      headers: {
        "Cache-Control": "public, max-age=86400, s-maxage=86400, immutable",
      },
    }
  );
}
