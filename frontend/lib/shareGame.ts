import { Chess, DEFAULT_POSITION } from "chess.js";
import type { GameAnalysisResponse, MoveAnalysis } from "@/lib/api";
import type { AnalysisPlayer } from "@/components/AnalysisWorkspace";
import { calculateGameReport, whiteWinChance } from "@/lib/gameReport";

export const SHARE_GRADE_TO_CODE: Record<string, string> = {
  BRILLIANT: "R",
  GREAT: "T",
  BOOK: "K",
  BEST: "B",
  EXCELLENT: "E",
  GOOD: "G",
  INACCURACY: "I",
  MISS: "S",
  MISTAKE: "M",
  BLUNDER: "L",
};

export const SHARE_CODE_TO_GRADE: Record<string, string> = Object.fromEntries(
  Object.entries(SHARE_GRADE_TO_CODE).map(([grade, code]) => [code, grade])
);

export interface CompactSharePayload {
  v: 1;
  /** Compact movetext PGN (stripped of clock comments & bulky headers) */
  p: string;
  /** [name, rating, localAvatarOrNull] */
  w: [string, number | null, string | null];
  b: [string, number | null, string | null];
  /** Per-ply 1-char classification codes */
  c: string;
  /** Per-ply eval_after in tenths of a pawn (rounded integer) */
  e: number[];
  /** Starting position eval in tenths of a pawn */
  e0?: number;
  /** Opening name */
  o?: string;
  /** Result string: "1-0" | "0-1" | "1/2-1/2" | "*" */
  r?: string;
  /** Accuracy [white, black] rounded to 0.1 */
  a?: [number | null, number | null];
  /** Estimated game rating [white, black] */
  g?: [number | null, number | null];
}

export interface FeaturedPosition {
  index: number;
  fen: string;
  from: string;
  to: string;
  san: string;
  classification: string;
  isBrilliant: boolean;
  flipped: boolean;
}

export interface DecodedShareGame {
  payload: CompactSharePayload;
  pgn: string;
  white: AnalysisPlayer;
  black: AnalysisPlayer;
  analysis: GameAnalysisResponse;
  fens: string[];
  featured: FeaturedPosition | null;
  report: ReturnType<typeof calculateGameReport>;
  result: string;
  openingName?: string;
}

function bytesToBase64Url(bytes: Uint8Array): string {
  let binary = "";
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  const base64 =
    typeof btoa === "function"
      ? btoa(binary)
      : Buffer.from(bytes).toString("base64");
  return base64.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function base64UrlToBytes(input: string): Uint8Array {
  const padded = input.replace(/-/g, "+").replace(/_/g, "/");
  const padLen = (4 - (padded.length % 4)) % 4;
  const base64 = padded + "=".repeat(padLen);
  if (typeof atob === "function") {
    const binary = atob(base64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    return bytes;
  }
  return new Uint8Array(Buffer.from(base64, "base64"));
}

async function deflateBytes(input: Uint8Array): Promise<Uint8Array> {
  const stream = new Blob([input as BlobPart]).stream().pipeThrough(new CompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

async function inflateBytes(input: Uint8Array): Promise<Uint8Array> {
  const stream = new Blob([input as BlobPart]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

function parseNumericRating(value?: string | number | null): number | null {
  if (value === null || value === undefined || value === "") return null;
  const n = typeof value === "number" ? value : Number(String(value).trim());
  return Number.isFinite(n) && n > 0 && n <= 4000 ? Math.round(n) : null;
}

function sanitizeAvatarForShare(avatar?: string | null): string | null {
  if (!avatar) return null;
  // Only allow short relative asset paths so share URLs stay compact and safe.
  if (/^\/(avatars|bots)\/[a-zA-Z0-9._/-]+$/.test(avatar) && avatar.length <= 80) {
    return avatar;
  }
  return null;
}

function clampEvalTenths(value?: number): number {
  if (typeof value !== "number" || !Number.isFinite(value)) return 0;
  return Math.max(-999, Math.min(999, Math.round(value * 10)));
}

/**
 * Strip headers, clock comments, and excess whitespace from a PGN to keep share URLs tiny.
 */
export function extractCompactMovetext(pgn: string): string {
  try {
    const chess = new Chess();
    chess.loadPgn(pgn);
    const history = chess.history();
    const parts: string[] = [];
    for (let i = 0; i < history.length; i++) {
      if (i % 2 === 0) parts.push(`${Math.floor(i / 2) + 1}.${history[i]}`);
      else parts.push(history[i]);
    }
    return parts.join(" ");
  } catch {
    return pgn
      .replace(/\[[^\]]*\]/g, " ")
      .replace(/\{[^}]*\}/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }
}

export function buildExportPgn(options: {
  pgn: string;
  white?: AnalysisPlayer;
  black?: AnalysisPlayer;
  openingName?: string;
  openingEco?: string;
  result?: string;
}): string {
  const { pgn, white, black, openingName, openingEco, result } = options;
  const movetext = (() => {
    try {
      const chess = new Chess();
      chess.loadPgn(pgn);
      const history = chess.history();
      const tokens: string[] = [];
      for (let i = 0; i < history.length; i++) {
        if (i % 2 === 0) tokens.push(`${Math.floor(i / 2) + 1}. ${history[i]}`);
        else tokens.push(history[i]);
      }
      return tokens.join(" ");
    } catch {
      return pgn.replace(/\[[^\]]*\]/g, " ").replace(/\s+/g, " ").trim();
    }
  })();

  const finalResult =
    result && ["1-0", "0-1", "1/2-1/2", "*"].includes(result)
      ? result
      : pgn.match(/\[Result\s+"([^"]+)"\]/)?.[1] || "*";
  const dateHeader =
    pgn.match(/\[Date\s+"([^"]+)"\]/)?.[1] ||
    new Date().toISOString().slice(0, 10).replace(/-/g, ".");

  const headers: string[] = [
    `[Event "Chesslysis Reviewed Game"]`,
    `[Site "Chesslysis"]`,
    `[Date "${dateHeader}"]`,
    `[White "${(white?.name || "White").replace(/"/g, "")}"]`,
    `[Black "${(black?.name || "Black").replace(/"/g, "")}"]`,
    `[Result "${finalResult}"]`,
  ];
  const wElo = parseNumericRating(white?.rating);
  const bElo = parseNumericRating(black?.rating);
  if (wElo) headers.push(`[WhiteElo "${wElo}"]`);
  if (bElo) headers.push(`[BlackElo "${bElo}"]`);
  if (openingEco) headers.push(`[ECO "${openingEco.replace(/"/g, "")}"]`);
  if (openingName) headers.push(`[Opening "${openingName.replace(/"/g, "")}"]`);

  return `${headers.join("\n")}\n\n${movetext} ${finalResult}`.trim();
}

export function createSharePayload(options: {
  pgn: string;
  moves: MoveAnalysis[];
  fens: string[];
  white?: AnalysisPlayer;
  black?: AnalysisPlayer;
  openingName?: string;
  result?: string;
}): CompactSharePayload {
  const { pgn, moves, fens, white, black, openingName, result } = options;
  const report = calculateGameReport(moves, fens, {
    white: white?.rating,
    black: black?.rating,
  });

  const codes = moves
    .map((m) => SHARE_GRADE_TO_CODE[m.classification?.toUpperCase() || ""] || "_")
    .join("");
  const evals = moves.map((m) => clampEvalTenths(m.eval_after));
  const e0 = moves.length ? clampEvalTenths(moves[0].eval_before) : 0;

  return {
    v: 1,
    p: extractCompactMovetext(pgn),
    w: [
      (white?.name || "White").slice(0, 32),
      parseNumericRating(white?.rating),
      sanitizeAvatarForShare(white?.avatar),
    ],
    b: [
      (black?.name || "Black").slice(0, 32),
      parseNumericRating(black?.rating),
      sanitizeAvatarForShare(black?.avatar),
    ],
    c: codes,
    e: evals,
    ...(e0 !== 0 ? { e0 } : {}),
    ...(openingName ? { o: openingName.slice(0, 60) } : {}),
    ...(result && ["1-0", "0-1", "1/2-1/2"].includes(result) ? { r: result } : {}),
    a: [
      report.white.accuracy !== null ? Math.round(report.white.accuracy * 10) / 10 : null,
      report.black.accuracy !== null ? Math.round(report.black.accuracy * 10) / 10 : null,
    ],
    g: [report.white.rating, report.black.rating],
  };
}

export async function encodeSharePayload(payload: CompactSharePayload): Promise<string> {
  const json = JSON.stringify(payload);
  const bytes = new TextEncoder().encode(json);
  try {
    if (typeof CompressionStream !== "undefined") {
      const compressed = await deflateBytes(bytes);
      return `v1.${bytesToBase64Url(compressed)}`;
    }
  } catch {
    // Fallback to uncompressed base64url below
  }
  return `j1.${bytesToBase64Url(bytes)}`;
}

export async function decodeShareToken(token: string): Promise<CompactSharePayload | null> {
  try {
    if (!token || token.length > 16000) return null;
    let json: string;
    if (token.startsWith("v1.")) {
      if (typeof DecompressionStream === "undefined") return null;
      const bytes = base64UrlToBytes(token.slice(3));
      const inflated = await inflateBytes(bytes);
      json = new TextDecoder().decode(inflated);
    } else if (token.startsWith("j1.")) {
      const bytes = base64UrlToBytes(token.slice(3));
      json = new TextDecoder().decode(bytes);
    } else {
      return null;
    }
    const parsed = JSON.parse(json) as Partial<CompactSharePayload>;
    if (parsed?.v !== 1 || typeof parsed.p !== "string" || !Array.isArray(parsed.w) || !Array.isArray(parsed.b)) {
      return null;
    }
    return {
      v: 1,
      p: parsed.p,
      w: [String(parsed.w[0] || "White"), parsed.w[1] ?? null, sanitizeAvatarForShare(parsed.w[2])],
      b: [String(parsed.b[0] || "Black"), parsed.b[1] ?? null, sanitizeAvatarForShare(parsed.b[2])],
      c: typeof parsed.c === "string" ? parsed.c : "",
      e: Array.isArray(parsed.e) ? parsed.e.map((n) => (Number.isFinite(Number(n)) ? Number(n) : 0)) : [],
      e0: typeof parsed.e0 === "number" ? parsed.e0 : 0,
      o: typeof parsed.o === "string" ? parsed.o : undefined,
      r: typeof parsed.r === "string" ? parsed.r : undefined,
      a: Array.isArray(parsed.a) ? [parsed.a[0] ?? null, parsed.a[1] ?? null] : undefined,
      g: Array.isArray(parsed.g) ? [parsed.g[0] ?? null, parsed.g[1] ?? null] : undefined,
    };
  } catch {
    return null;
  }
}

export function pickFeaturedPosition(
  fens: string[],
  moves: Array<{ move_san: string; move_uci: string; classification?: string }>
): FeaturedPosition | null {
  if (!moves.length || fens.length < 2) return null;
  const brilliantIndex = moves.findIndex((m) => m.classification?.toUpperCase() === "BRILLIANT");
  const index = brilliantIndex >= 0 ? brilliantIndex : moves.length - 1;
  const move = moves[index];
  const uci = move.move_uci || "";
  const from = uci.length >= 4 ? uci.slice(0, 2) : "";
  const to = uci.length >= 4 ? uci.slice(2, 4) : "";
  const fen = fens[index + 1] || fens[fens.length - 1];
  const classification = (move.classification || "GOOD").toUpperCase();

  return {
    index,
    fen,
    from,
    to,
    san: move.move_san,
    classification,
    isBrilliant: brilliantIndex >= 0,
    flipped: false,
  };
}

export function hydrateShareGame(payload: CompactSharePayload): DecodedShareGame | null {
  try {
    const chess = new Chess();
    chess.loadPgn(payload.p);
    const verboseMoves = chess.history({ verbose: true });
    if (!verboseMoves.length) return null;

    const replay = new Chess();
    const fens: string[] = [DEFAULT_POSITION];
    let blunders = 0;
    let mistakes = 0;
    let inaccuracies = 0;

    const moves: MoveAnalysis[] = verboseMoves.map((mv, i) => {
      replay.move(mv);
      const fenAfter = replay.fen();
      fens.push(fenAfter);

      const code = payload.c[i] || "_";
      const classification = SHARE_CODE_TO_GRADE[code] || "";
      if (classification === "BLUNDER") blunders++;
      else if (classification === "MISTAKE") mistakes++;
      else if (classification === "INACCURACY") inaccuracies++;

      const evalBefore = i === 0 ? (payload.e0 ?? 0) / 10 : (payload.e[i - 1] ?? 0) / 10;
      const evalAfter = (payload.e[i] ?? 0) / 10;
      const uci = `${mv.from}${mv.to}${mv.promotion || ""}`;

      return {
        move_san: mv.san,
        move_uci: uci,
        classification,
        classificationStatus: classification ? "completed" : "pending",
        eval_before: evalBefore,
        eval_after: evalAfter,
        eval_delta: Math.round((evalAfter - evalBefore) * 100) / 100,
        best_move: "",
        best_move_explanation: "",
        continuation: [],
        position_delta: {
          move_uci: uci,
          move_san: mv.san,
          color: mv.color === "w" ? "white" : "black",
          piece_moved: mv.piece,
          from_square: mv.from,
          to_square: mv.to,
          captured_piece: mv.captured || null,
          new_attackers_on_moved_piece: [],
          removed_attackers_on_moved_piece: [],
          new_pieces_attacked_by_move: [],
          removed_pieces_attacked_by_move: [],
          pieces_losing_defenders: [],
          pieces_gaining_defenders: [],
          opened_files: [],
          closed_files: [],
          opened_diagonals: [],
          closed_diagonals: [],
          mobility_delta: 0,
          king_safety_delta: 0,
          material_delta: 0,
          pins_created: [],
          forks_created: [],
          discoveries_created: [],
          checks_available: fenAfter.includes("+") || mv.san.includes("+"),
          moved_piece_attacked: false,
          moved_piece_defender_count_after: 0,
          piece_moved_value: 0,
          new_isolated_pawns: [],
          new_doubled_pawns: [],
          new_passed_pawns: [],
          castling_rights_changed: false,
          is_check: mv.san.includes("+") || mv.san.includes("#"),
          is_castling: mv.san === "O-O" || mv.san === "O-O-O",
          is_en_passant: mv.flags.includes("e"),
          is_promotion: Boolean(mv.promotion),
        },
        concepts_matched: [],
        reasoning_chain: [],
        explanation: "",
        lesson: "",
        explanation_source: "shared",
      };
    });

    const white: AnalysisPlayer = {
      name: payload.w[0] || "White",
      rating: payload.w[1] ?? undefined,
      avatar: payload.w[2] ?? undefined,
    };
    const black: AnalysisPlayer = {
      name: payload.b[0] || "Black",
      rating: payload.b[1] ?? undefined,
      avatar: payload.b[2] ?? undefined,
    };

    const result =
      payload.r ||
      (replay.isCheckmate()
        ? replay.turn() === "w"
          ? "0-1"
          : "1-0"
        : replay.isDraw()
          ? "1/2-1/2"
          : "*");

    const report = calculateGameReport(moves, fens, {
      white: white.rating,
      black: black.rating,
    });
    const featured = pickFeaturedPosition(fens, moves);
    const fullPgn = buildExportPgn({
      pgn: payload.p,
      white,
      black,
      openingName: payload.o,
      result,
    });

    return {
      payload,
      pgn: fullPgn,
      white,
      black,
      analysis: {
        game_id: "shared",
        moves,
        summary: {
          total_blunders: blunders,
          total_mistakes: mistakes,
          total_inaccuracies: inaccuracies,
          key_moments: [],
          recurring_weaknesses: [],
        },
      },
      fens,
      featured,
      report,
      result,
      openingName: payload.o,
    };
  } catch {
    return null;
  }
}

export function buildEvalGraphPolyline(moves: MoveAnalysis[], width: number, height: number): {
  areaPath: string;
  midY: number;
} {
  const midY = height / 2;
  if (!moves.length) {
    return { areaPath: `M 0 ${midY} L ${width} ${midY} L ${width} ${height} L 0 ${height} Z`, midY };
  }
  const points: string[] = [];
  const startChance = whiteWinChance(moves[0].eval_before ?? 0);
  points.push(`0,${(height - (startChance / 100) * height).toFixed(1)}`);
  moves.forEach((m, i) => {
    const chance = whiteWinChance(m.eval_after ?? 0);
    const x = (((i + 1) / moves.length) * width).toFixed(1);
    const y = (height - (chance / 100) * height).toFixed(1);
    points.push(`${x},${y}`);
  });
  return {
    areaPath: `M ${points.join(" L ")} L ${width},${height} L 0,${height} Z`,
    midY,
  };
}
