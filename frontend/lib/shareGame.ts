import { Chess, DEFAULT_POSITION } from "chess.js";
import type { GameAnalysisResponse, MoveAnalysis } from "@/lib/api";
import type { AnalysisPlayer } from "@/components/AnalysisWorkspace";
import { calculateGameReport, whiteWinChance } from "@/lib/gameReport";

export const SHARE_GRADE_TO_CODE: Record<string, string> = {
  BRILLIANT: "R",
  GREAT: "T",
  BOOK: "K",
  FORCED: "F",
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

export const BOARD_THEME_PALETTE: Record<string, { light: string; dark: string }> = {
  forest: { light: "#e9edcf", dark: "#769653" },
  walnut: { light: "#efdab4", dark: "#a77956" },
  slate: { light: "#e1e8ed", dark: "#688499" },
  graphite: { light: "#e1ded8", dark: "#777b80" },
};

export const PIECE_THEME_DIR: Record<string, string> = {
  maestro: "maestro",
  wood: "wood",
  glass: "glass",
  merida: "merida",
  staunty: "staunty",
  sahne: "sahne",
  chessnut: "chessnut",
  minimal: "",
};

const MAX_DATA_AVATAR_LEN = 45_000;

export interface CompactSharePayload {
  v: 1;
  /** Space-separated SAN movetext */
  p: string;
  /** [name, rating, avatarUrlOrDataUriOrNull] */
  w: [string, number | null, string | null];
  b: [string, number | null, string | null];
  /** Per-ply 1-char classification codes */
  c: string;
  /** Per-ply eval_after in tenths of a pawn */
  e: number[];
  /** Starting position eval in tenths of a pawn */
  e0?: number;
  /** Opening name */
  o?: string;
  /** Result string: "1-0" | "0-1" | "1/2-1/2" | "*" */
  r?: string;
  /** User's board theme key */
  bt?: string;
  /** User's piece theme key */
  pt?: string;
}

export interface FeaturedPosition {
  index: number;
  fen: string;
  from: string;
  to: string;
  san: string;
  classification: string;
  isBrilliant: boolean;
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
  boardTheme: string;
  pieceTheme: string;
}

function parseNumericRating(value?: string | number | null): number | null {
  if (value === null || value === undefined || value === "") return null;
  const n = typeof value === "number" ? value : Number(String(value).trim());
  return Number.isFinite(n) && n > 0 && n <= 4000 ? Math.round(n) : null;
}

export function sanitizeAvatarForStorage(avatar?: string | null): string | null {
  if (!avatar || typeof avatar !== "string") return null;
  if (/^\/(avatars|bots)\/[a-zA-Z0-9._/-]+$/.test(avatar) && avatar.length <= 100) {
    return avatar;
  }
  if (/^data:image\/(png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=]+$/.test(avatar) && avatar.length <= MAX_DATA_AVATAR_LEN) {
    return avatar;
  }
  return null;
}

export function resolveShareAvatarSrc(name: string, stored?: string | null): string {
  const safe = sanitizeAvatarForStorage(stored);
  if (safe) return safe;
  // Deterministic FNV-1a fallback matching frontend/lib/avatars.ts
  const clean = (name || "player").trim().toLowerCase() || "player";
  let hash = 2166136261;
  for (let i = 0; i < clean.length; i++) {
    hash = Math.imul(hash ^ clean.charCodeAt(i), 16777619);
  }
  const index = String((hash >>> 0) % 256).padStart(3, "0");
  return `/avatars/avatar-${index}.svg`;
}

function clampEvalTenths(value?: number): number {
  if (typeof value !== "number" || !Number.isFinite(value)) return 0;
  return Math.max(-999, Math.min(999, Math.round(value * 10)));
}

export function extractCompactMovetext(pgn: string): string {
  try {
    const chess = new Chess();
    chess.loadPgn(pgn);
    return chess.history().join(" ");
  } catch {
    return pgn
      .replace(/\[[^\]]*\]/g, " ")
      .replace(/\{[^}]*\}/g, " ")
      .replace(/\d+\.+/g, " ")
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
      const raw = pgn.trim();
      const numbered = /\d+\./.test(raw) || raw.includes("[")
        ? raw
        : raw.split(/\s+/).filter(Boolean).map((san, i) => (i % 2 === 0 ? `${Math.floor(i / 2) + 1}. ${san}` : san)).join(" ");
      chess.loadPgn(numbered);
      return chess.history().map((san, i) => (i % 2 === 0 ? `${Math.floor(i / 2) + 1}. ${san}` : san)).join(" ");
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
  white?: AnalysisPlayer;
  black?: AnalysisPlayer;
  openingName?: string;
  result?: string;
  boardTheme?: string;
  pieceTheme?: string;
}): CompactSharePayload {
  const { pgn, moves, white, black, openingName, result, boardTheme, pieceTheme } = options;

  const codes = moves
    .map((m) => SHARE_GRADE_TO_CODE[m.classification?.toUpperCase() || ""] || "_")
    .join("");
  const evals = moves.map((m) => clampEvalTenths(m.eval_after));
  const e0 = moves.length ? clampEvalTenths(moves[0].eval_before) : 0;

  return {
    v: 1,
    p: extractCompactMovetext(pgn),
    w: [
      (white?.name || "White").slice(0, 40),
      parseNumericRating(white?.rating),
      sanitizeAvatarForStorage(white?.avatar),
    ],
    b: [
      (black?.name || "Black").slice(0, 40),
      parseNumericRating(black?.rating),
      sanitizeAvatarForStorage(black?.avatar),
    ],
    c: codes,
    e: evals,
    ...(e0 !== 0 ? { e0 } : {}),
    ...(openingName ? { o: openingName.slice(0, 80) } : {}),
    ...(result && ["1-0", "0-1", "1/2-1/2"].includes(result) ? { r: result } : {}),
    bt: boardTheme && Object.hasOwn(BOARD_THEME_PALETTE, boardTheme) ? boardTheme : "walnut",
    pt: pieceTheme && Object.hasOwn(PIECE_THEME_DIR, pieceTheme) ? pieceTheme : "merida",
  };
}

export function validateSharePayload(raw: unknown): CompactSharePayload | null {
  if (!raw || typeof raw !== "object") return null;
  const p = raw as Partial<CompactSharePayload>;
  if (
    p.v !== 1 ||
    typeof p.p !== "string" ||
    p.p.length < 1 ||
    p.p.length > 8000 ||
    !Array.isArray(p.w) ||
    !Array.isArray(p.b) ||
    typeof p.c !== "string" ||
    p.c.length > 600 ||
    !Array.isArray(p.e) ||
    p.e.length > 600
  ) {
    return null;
  }

  return {
    v: 1,
    p: p.p.trim(),
    w: [String(p.w[0] || "White").slice(0, 40), parseNumericRating(p.w[1]), sanitizeAvatarForStorage(p.w[2])],
    b: [String(p.b[0] || "Black").slice(0, 40), parseNumericRating(p.b[1]), sanitizeAvatarForStorage(p.b[2])],
    c: p.c.replace(/[^RTKFBEGISML_]/g, "_"),
    e: p.e.map((n) => (typeof n === "number" && Number.isFinite(n) ? Math.max(-999, Math.min(999, Math.round(n))) : 0)),
    ...(typeof p.e0 === "number" && Number.isFinite(p.e0) ? { e0: Math.max(-999, Math.min(999, Math.round(p.e0))) } : {}),
    ...(typeof p.o === "string" && p.o.trim() ? { o: p.o.trim().slice(0, 80) } : {}),
    ...(typeof p.r === "string" && ["1-0", "0-1", "1/2-1/2"].includes(p.r) ? { r: p.r } : {}),
    bt: typeof p.bt === "string" && Object.hasOwn(BOARD_THEME_PALETTE, p.bt) ? p.bt : "walnut",
    pt: typeof p.pt === "string" && Object.hasOwn(PIECE_THEME_DIR, p.pt) ? p.pt : "merida",
  };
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
  return {
    index,
    fen: fens[index + 1] || fens[fens.length - 1],
    from: uci.length >= 4 ? uci.slice(0, 2) : "",
    to: uci.length >= 4 ? uci.slice(2, 4) : "",
    san: move.move_san,
    classification: (move.classification || "GOOD").toUpperCase(),
    isBrilliant: brilliantIndex >= 0,
  };
}

export function hydrateShareGame(payload: CompactSharePayload): DecodedShareGame | null {
  try {
    const chess = new Chess();
    const raw = payload.p.trim();
    if (!raw) return null;
    const numbered = /\d+\./.test(raw)
      ? raw
      : raw.split(/\s+/).filter(Boolean).map((san, i) => (i % 2 === 0 ? `${Math.floor(i / 2) + 1}.${san}` : san)).join(" ");
    chess.loadPgn(numbered);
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

      const classification = SHARE_CODE_TO_GRADE[payload.c[i] || "_"] || "";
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

    const whiteName = payload.w[0] || "White";
    const blackName = payload.b[0] || "Black";
    const white: AnalysisPlayer = {
      name: whiteName,
      rating: payload.w[1] ?? undefined,
      avatar: resolveShareAvatarSrc(whiteName, payload.w[2]),
    };
    const black: AnalysisPlayer = {
      name: blackName,
      rating: payload.b[1] ?? undefined,
      avatar: resolveShareAvatarSrc(blackName, payload.b[2]),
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

    const report = calculateGameReport(moves, fens, { white: white.rating, black: black.rating });
    const featured = pickFeaturedPosition(fens, moves);
    const fullPgn = buildExportPgn({ pgn: payload.p, white, black, openingName: payload.o, result });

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
      boardTheme: payload.bt && Object.hasOwn(BOARD_THEME_PALETTE, payload.bt) ? payload.bt : "walnut",
      pieceTheme: payload.pt && Object.hasOwn(PIECE_THEME_DIR, payload.pt) ? payload.pt : "merida",
    };
  } catch {
    return null;
  }
}

export function buildEvalGraphPolyline(moves: MoveAnalysis[], width: number, height: number): {
  areaPath: string;
  midY: number;
  dots: Array<{ x: number; y: number; grade: string }>;
} {
  const midY = height / 2;
  if (!moves.length) {
    return { areaPath: `M 0 ${midY} L ${width} ${midY} L ${width} ${height} L 0 ${height} Z`, midY, dots: [] };
  }
  const DOT_GRADES = new Set(["BRILLIANT", "GREAT", "INACCURACY", "MISTAKE", "MISS", "BLUNDER"]);
  const points: string[] = [`0,${(height - (whiteWinChance(moves[0].eval_before ?? 0) / 100) * height).toFixed(1)}`];
  const dots: Array<{ x: number; y: number; grade: string }> = [];

  moves.forEach((m, i) => {
    const chance = whiteWinChance(m.eval_after ?? 0);
    const xNum = ((i + 1) / moves.length) * width;
    const yNum = height - (chance / 100) * height;
    points.push(`${xNum.toFixed(1)},${yNum.toFixed(1)}`);
    const grade = (m.classification || "").toUpperCase();
    if (DOT_GRADES.has(grade)) {
      dots.push({ x: Math.max(4, Math.min(width - 4, xNum)), y: Math.max(4, Math.min(height - 4, yNum)), grade });
    }
  });

  return {
    areaPath: `M ${points.join(" L ")} L ${width},${height} L 0,${height} Z`,
    midY,
    dots,
  };
}
