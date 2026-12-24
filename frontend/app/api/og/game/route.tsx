import { ImageResponse } from "next/og";
import { NextRequest } from "next/server";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { Chess } from "chess.js";
import {
  BOARD_THEME_PALETTE,
  buildEvalGraphPolyline,
  hydrateShareGame,
  PIECE_THEME_DIR,
} from "@/lib/shareGame";
import { getSharedGamesCollection, isMongoConfigured } from "@/lib/mongodb";
import { REPORT_COLORS } from "@/lib/gameReport";

export const runtime = "nodejs";

const WIDTH = 1104;
const HEIGHT = 624;
const BOARD_SIZE = 624;
const SQ_SIZE = BOARD_SIZE / 8; // 78px exact integer

const FILES = ["a", "b", "c", "d", "e", "f", "g", "h"];
const RANKS = ["8", "7", "6", "5", "4", "3", "2", "1"];

const TINT_BY_GRADE: Record<string, string> = {
  BRILLIANT: "rgba(38, 194, 163, 0.58)",
  GREAT: "rgba(116, 155, 191, 0.58)",
  BEST: "rgba(129, 182, 76, 0.55)",
  EXCELLENT: "rgba(150, 188, 75, 0.55)",
  GOOD: "rgba(149, 183, 118, 0.52)",
  BOOK: "rgba(213, 164, 125, 0.55)",
  FORCED: "rgba(150, 175, 139, 0.55)",
  INACCURACY: "rgba(247, 198, 49, 0.55)",
  MISS: "rgba(255, 119, 105, 0.55)",
  MISTAKE: "rgba(230, 145, 44, 0.58)",
  BLUNDER: "rgba(250, 65, 45, 0.58)",
};

const DISPLAY_ROWS: Array<{ grade: string; label: string }> = [
  { grade: "BRILLIANT", label: "Brilliant" },
  { grade: "GREAT", label: "Great" },
  { grade: "BEST", label: "Best" },
  { grade: "EXCELLENT", label: "Excellent" },
  { grade: "INACCURACY", label: "Inaccuracy" },
  { grade: "MISTAKE", label: "Mistake" },
  { grade: "MISS", label: "Miss" },
  { grade: "BLUNDER", label: "Blunder" },
];

const pieceCache = new Map<string, string>();
const avatarCache = new Map<string, string | null>();
let logoCache: string | null = null;
let fontCache: Array<{ name: string; data: ArrayBuffer; weight: 500 | 700 | 800; style: "normal" }> | null = null;

async function getFonts() {
  if (fontCache) return fontCache;
  try {
    const urls: Array<{ weight: 500 | 700 | 800; url: string }> = [
      { weight: 500, url: "https://cdn.jsdelivr.net/fontsource/fonts/inter@latest/latin-500-normal.woff" },
      { weight: 700, url: "https://cdn.jsdelivr.net/fontsource/fonts/inter@latest/latin-700-normal.woff" },
      { weight: 800, url: "https://cdn.jsdelivr.net/fontsource/fonts/inter@latest/latin-800-normal.woff" },
    ];
    const loaded = await Promise.all(
      urls.map(async ({ weight, url }) => {
        const res = await fetch(url, { signal: AbortSignal.timeout(4000) });
        if (!res.ok) throw new Error("font fetch failed");
        return { name: "Inter", data: await res.arrayBuffer(), weight, style: "normal" as const };
      })
    );
    fontCache = loaded;
    return fontCache;
  } catch {
    return [];
  }
}

async function getLogoDataUrl(): Promise<string> {
  if (logoCache) return logoCache;
  const iconPath = path.join(process.cwd(), "public", "icon.png");
  const buf = await readFile(iconPath);
  logoCache = `data:image/png;base64,${buf.toString("base64")}`;
  return logoCache;
}

async function getPieceDataUrl(code: string, pieceTheme: string): Promise<string> {
  const dir = PIECE_THEME_DIR[pieceTheme] ?? "merida";
  const cacheKey = `${dir}:${code}`;
  const cached = pieceCache.get(cacheKey);
  if (cached) return cached;
  const candidates = dir
    ? [
        path.join(process.cwd(), "public", "pieces", dir, `${code}.svg`),
        path.join(process.cwd(), "public", "pieces", `${code}.svg`),
      ]
    : [path.join(process.cwd(), "public", "pieces", `${code}.svg`)];
  for (const svgPath of candidates) {
    try {
      const svg = await readFile(svgPath);
      const dataUrl = `data:image/svg+xml;base64,${svg.toString("base64")}`;
      pieceCache.set(cacheKey, dataUrl);
      return dataUrl;
    } catch {
      // try fallback
    }
  }
  return "";
}

async function getAvatarDataUrl(src?: string | null): Promise<string | null> {
  if (!src) return null;
  // Satori supports PNG, JPEG, GIF, and SVG data URLs (NOT WebP).
  if (/^data:image\/(png|jpeg|jpg|gif);base64,/.test(src)) return src;
  if (src.startsWith("data:")) return null;
  if (!/^\/(avatars|bots)\/[a-zA-Z0-9._/-]+$/.test(src)) return null;
  if (avatarCache.has(src)) return avatarCache.get(src) ?? null;
  try {
    const safePath = path.normalize(src).replace(/^(\.\.(\/|\\|$))+/, "");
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
      avatarCache.set(src, null);
      return null;
    }
    const url = `data:${mime};base64,${data.toString("base64")}`;
    avatarCache.set(src, url);
    return url;
  } catch {
    avatarCache.set(src, null);
    return null;
  }
}

function ClassificationSvgIcon({ grade, size }: { grade: string; size: number }) {
  const iconSize = Math.round(size * 0.66);
  switch (grade) {
    case "BRILLIANT":
      return (
        <svg width={iconSize} height={iconSize} viewBox="0 0 24 24" fill="#ffffff">
          <rect x="6" y="3.5" width="3.4" height="11" rx="1.7" />
          <circle cx="7.7" cy="19" r="1.9" />
          <rect x="14.6" y="3.5" width="3.4" height="11" rx="1.7" />
          <circle cx="16.3" cy="19" r="1.9" />
        </svg>
      );
    case "GREAT":
      return (
        <svg width={iconSize} height={iconSize} viewBox="0 0 24 24" fill="#ffffff">
          <rect x="10.2" y="3.5" width="3.6" height="11" rx="1.8" />
          <circle cx="12" cy="19" r="2" />
        </svg>
      );
    case "BEST":
      return (
        <svg width={iconSize} height={iconSize} viewBox="0 0 24 24" fill="#ffffff">
          <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" />
        </svg>
      );
    case "EXCELLENT":
      return (
        <svg width={iconSize} height={iconSize} viewBox="0 0 24 24" fill="#ffffff">
          <path d="M3 10.5C3 9.67 3.67 9 4.5 9H6.5C7.05 9 7.5 9.45 7.5 10V20C7.5 20.55 7.05 21 6.5 21H4.5C3.67 21 3 20.33 3 19.5V10.5Z" />
          <path d="M9.5 10.2L12.6 4.1C13.05 3.25 14.1 2.9 14.95 3.35C15.55 3.67 15.88 4.33 15.77 5L15.1 9H19.4C20.68 9 21.65 10.17 21.4 11.42L20.1 18.42C19.89 19.49 18.95 20.25 17.86 20.25H10.5C9.67 20.25 9 19.58 9 18.75V11.1C9 10.78 9.2 10.45 9.5 10.2Z" />
        </svg>
      );
    case "FORCED":
      return (
        <svg width={iconSize} height={iconSize} viewBox="0 0 24 24" fill="none" stroke="#ffffff" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 12h14" />
          <path d="M13 6l6 6-6 6" />
        </svg>
      );
    case "BOOK":
      return (
        <svg width={iconSize} height={iconSize} viewBox="0 0 24 24" fill="#ffffff">
          <path d="M2 4h5.5A4.5 4.5 0 0 1 11 5.7v14a5 5 0 0 0-4-1.5H2z" />
          <path d="M22 4h-5.5A4.5 4.5 0 0 0 13 5.7v14a5 5 0 0 1 4-1.5h5z" />
        </svg>
      );
    case "GOOD":
      return (
        <svg width={iconSize} height={iconSize} viewBox="0 0 24 24" fill="none" stroke="#ffffff" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 13l4 4L19 7" />
        </svg>
      );
    case "INACCURACY":
      return (
        <div style={{ fontSize: Math.round(size * 0.54), fontWeight: 800, color: "#342a10", display: "flex", lineHeight: 1 }}>
          ?!
        </div>
      );
    case "MISTAKE":
      return (
        <div style={{ fontSize: Math.round(size * 0.6), fontWeight: 800, color: "#ffffff", display: "flex", lineHeight: 1 }}>
          ?
        </div>
      );
    case "MISS":
      return (
        <svg width={iconSize} height={iconSize} viewBox="0 0 24 24" fill="none" stroke="#ffffff" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M6 18L18 6M6 6l12 12" />
        </svg>
      );
    case "BLUNDER":
      return (
        <svg width={Math.round(size * 0.76)} height={Math.round(size * 0.76)} viewBox="0 0 24 24" fill="none" stroke="#ffffff" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M4.2 8.2C4.2 6.1 5.7 4.7 7.6 4.7C9.4 4.7 10.7 5.9 10.7 7.5C10.7 9.1 9.4 9.9 8.2 10.7C7.6 11.1 7.4 11.7 7.4 12.6" />
          <circle cx="7.4" cy="17.8" r="1.4" fill="#ffffff" stroke="none" />
          <path d="M13.3 8.2C13.3 6.1 14.8 4.7 16.7 4.7C18.5 4.7 19.8 5.9 19.8 7.5C19.8 9.1 18.5 9.9 17.3 10.7C16.7 11.1 16.5 11.7 16.5 12.6" />
          <circle cx="16.5" cy="17.8" r="1.4" fill="#ffffff" stroke="none" />
        </svg>
      );
    default:
      return (
        <svg width={iconSize} height={iconSize} viewBox="0 0 24 24" fill="none" stroke="#ffffff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 13l4 4L19 7" />
        </svg>
      );
  }
}

export async function GET(req: NextRequest) {
  const id = req.nextUrl.searchParams.get("id") || "";
  const [doc, fonts, logoUrl] = await Promise.all([
    /^[A-Za-z0-9_-]{4,24}$/.test(id) && isMongoConfigured()
      ? getSharedGamesCollection()
          .then((col) => col.findOne({ _id: id, expiresAt: { $gt: new Date() } }))
          .catch(() => null)
      : Promise.resolve(null),
    getFonts(),
    getLogoDataUrl().catch(() => ""),
  ]);
  const game = doc?.payload ? hydrateShareGame(doc.payload) : null;
  const fontFamily = fonts.length ? "Inter" : "sans-serif";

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
            background: "#1c1b18",
            color: "#eeeed2",
            fontFamily,
            gap: 14,
          }}
        >
          {logoUrl && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={logoUrl} width={72} height={72} alt="" style={{ borderRadius: 16 }} />
          )}
          <div style={{ fontSize: 48, fontWeight: 800, color: "#f4f2ec", display: "flex" }}>
            Chesslysis
          </div>
          <div style={{ fontSize: 22, color: "#b7b4ab", display: "flex" }}>
            Chess Game Review &amp; Analysis
          </div>
        </div>
      ),
      { width: WIDTH, height: HEIGHT, fonts }
    );
  }

  const { featured, white, black, report, result, analysis, boardTheme, pieceTheme } = game;
  const palette = BOARD_THEME_PALETTE[boardTheme] || BOARD_THEME_PALETTE.walnut;
  const chess = new Chess(featured.fen);
  const board = chess.board();
  const inCheck = chess.isCheck();
  const turn = chess.turn();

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
      pieceUrls.set(code, await getPieceDataUrl(code, pieceTheme));
    })
  );

  const [whiteAvatarUrl, blackAvatarUrl] = await Promise.all([
    getAvatarDataUrl(white.avatar),
    getAvatarDataUrl(black.avatar),
  ]);

  const badgeColor = REPORT_COLORS[featured.classification] || "#81b64c";
  const moveTint = TINT_BY_GRADE[featured.classification] || "rgba(129, 182, 76, 0.55)";

  const whiteWon = result === "1-0";
  const blackWon = result === "0-1";

  const graphWidth = 424;
  const graphHeight = 68;
  const { areaPath, midY, dots } = buildEvalGraphPolyline(analysis.moves, graphWidth, graphHeight);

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
          background: "#1c1b18",
          fontFamily,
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
                const baseColor = isLight ? palette.light : palette.dark;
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
                          top: 4,
                          left: 5,
                          fontSize: 12,
                          fontWeight: 700,
                          color: isLight ? palette.dark : palette.light,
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
                          bottom: 3,
                          right: 5,
                          fontSize: 12,
                          fontWeight: 700,
                          color: isLight ? palette.dark : palette.light,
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

          {/* Exact SVG classification badge on featured move's target square */}
          {badgeFileIdx >= 0 && badgeRankIdx >= 0 && (
            <div
              style={{
                position: "absolute",
                left: Math.min(BOARD_SIZE - 36, Math.max(2, (badgeFileIdx + 1) * SQ_SIZE - 22)),
                top: Math.max(2, badgeRankIdx * SQ_SIZE - 10),
                width: 34,
                height: 34,
                borderRadius: 17,
                background: badgeColor,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                boxShadow: "0 2px 8px rgba(0,0,0,0.45)",
              }}
            >
              <ClassificationSvgIcon grade={featured.classification} size={30} />
            </div>
          )}
        </div>

        {/* Right: Analysis Report Panel (480x624) */}
        <div
          style={{
            width: WIDTH - BOARD_SIZE,
            height: HEIGHT,
            padding: "20px 28px 16px 28px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            background: "#1c1b18",
            color: "#eceae4",
          }}
        >
          {/* Eval graph WITH colored classification dots */}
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
              <line x1="0" y1={midY} x2={graphWidth} y2={midY} stroke="#8f8c82" strokeWidth="1.2" strokeDasharray="4 4" />
              {dots.map((dot, idx) => (
                <circle
                  key={idx}
                  cx={dot.x}
                  cy={dot.y}
                  r="4"
                  fill={REPORT_COLORS[dot.grade] || "#81b64c"}
                  stroke="#1c1b18"
                  strokeWidth="1.2"
                />
              ))}
            </svg>
          </div>

          {/* Players row */}
          <div
            style={{
              display: "flex",
              alignItems: "flex-end",
              paddingLeft: 146,
              gap: 14,
              marginTop: 4,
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
                  gap: 5,
                }}
              >
                <div
                  style={{
                    width: 62,
                    height: 62,
                    borderRadius: 14,
                    background: idx === 0 ? "#d9d7d0" : "#3a3832",
                    border: player.winner ? "3.5px solid #81b64c" : "2px solid #4b4942",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    overflow: "hidden",
                  }}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={player.avatar || player.fallback || ""}
                    width={player.avatar ? 62 : 44}
                    height={player.avatar ? 62 : 44}
                    alt=""
                    style={{ objectFit: "cover" }}
                  />
                </div>
                <div
                  style={{
                    fontSize: 14,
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
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{ display: "flex", alignItems: "center" }}>
              <div style={{ width: 146, fontSize: 15, fontWeight: 500, color: "#cfccc4", display: "flex" }}>
                Accuracy
              </div>
              <div style={{ display: "flex", gap: 14 }}>
                <div
                  style={{
                    width: 132,
                    height: 36,
                    borderRadius: 8,
                    background: "#f4f2ec",
                    color: "#1b1a17",
                    fontSize: 18,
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
                    height: 36,
                    borderRadius: 8,
                    background: "#11100e",
                    color: "#f4f2ec",
                    fontSize: 18,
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
              <div style={{ width: 146, fontSize: 15, fontWeight: 500, color: "#cfccc4", display: "flex" }}>
                Game Rating
              </div>
              <div style={{ display: "flex", gap: 14 }}>
                <div
                  style={{
                    width: 132,
                    height: 36,
                    borderRadius: 8,
                    background: "#f4f2ec",
                    color: "#1b1a17",
                    fontSize: 18,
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
                    height: 36,
                    borderRadius: 8,
                    background: "#11100e",
                    color: "#f4f2ec",
                    fontSize: 18,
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

          {/* Classification counts with exact SVG icons (including Excellent!) */}
          <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
            {DISPLAY_ROWS.map(({ grade, label }) => {
              const color = REPORT_COLORS[grade] || "#a8a6a2";
              const wCount = report.white.counts[grade] || 0;
              const bCount = report.black.counts[grade] || 0;

              return (
                <div key={grade} style={{ display: "flex", alignItems: "center", height: 25 }}>
                  <div style={{ width: 146, fontSize: 15, fontWeight: 500, color: "#cfccc4", display: "flex" }}>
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
                        fontSize: 16,
                        fontWeight: 700,
                        color,
                      }}
                    >
                      {wCount}
                    </div>
                    <div
                      style={{
                        width: 24,
                        height: 24,
                        borderRadius: 12,
                        background: color,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                      }}
                    >
                      <ClassificationSvgIcon grade={grade} size={22} />
                    </div>
                    <div
                      style={{
                        width: 110,
                        display: "flex",
                        justifyContent: "center",
                        fontSize: 16,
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

          {/* Real Chesslysis Logo Footer */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              paddingTop: 8,
              borderTop: "1px solid #35332d",
            }}
          >
            <div style={{ fontSize: 13, fontWeight: 500, color: "#9e9b94", display: "flex" }}>
              {featured.isBrilliant
                ? `Brilliant move: ${featured.san}`
                : `Final move: ${featured.san}`}
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              {logoUrl && (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={logoUrl}
                  width={26}
                  height={26}
                  alt=""
                  style={{ borderRadius: 6 }}
                />
              )}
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
      fonts,
      headers: {
        "Cache-Control": "public, max-age=86400, s-maxage=86400, immutable",
      },
    }
  );
}
