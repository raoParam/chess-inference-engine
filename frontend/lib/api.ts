/**
 * API Client for Chess Inferential Engine
 */

import type { EngineEval } from "@/lib/engine/stockfishEngine";
import { type PositionEval, buildAnalysisEvidence } from "@/lib/engine/gameAnalysis";
import { probeThreat } from "@/lib/engine/threatProbe";
import type {
  AnalysisEvidence,
  ExplanationResponse,
  MoveEvidence,
  MoveExplanationItem,
  ExplanationDetails,
} from "@/lib/types/evidence";

export interface PositionDelta {
  move_uci: string;
  move_san: string;
  color: string;
  piece_moved: string;
  from_square: string;
  to_square: string;
  captured_piece?: string | null;
  new_attackers_on_moved_piece: string[];
  removed_attackers_on_moved_piece: string[];
  new_pieces_attacked_by_move: string[];
  removed_pieces_attacked_by_move: string[];
  pieces_losing_defenders: Array<{ piece: string; square: string; before: number; after: number }>;
  pieces_gaining_defenders: Array<{ piece: string; square: string; before: number; after: number }>;
  opened_files: string[];
  closed_files: string[];
  opened_diagonals: string[];
  closed_diagonals: string[];
  mobility_delta: number;
  king_safety_delta: number;
  material_delta: number;
  pins_created: string[];
  forks_created: string[];
  discoveries_created: string[];
  checks_available: boolean;
  moved_piece_attacked: boolean;
  moved_piece_attacker_value?: number | null;
  moved_piece_defender_count_after: number;
  piece_moved_value: number;
  new_isolated_pawns: string[];
  new_doubled_pawns: string[];
  new_passed_pawns: string[];
  castling_rights_changed: boolean;
  is_check: boolean;
  is_castling: boolean;
  is_en_passant: boolean;
  is_promotion: boolean;
}

export interface ConceptMatch {
  concept_id: string;
  confidence: string;
  evidence: string[];
  disqualifiers_present: string[];
}

export interface MoveAnalysis extends ExplanationDetails {
  move_san: string;
  move_uci: string;
  classificationStatus?: "pending" | "analyzing" | "completed" | "failed" | "error";
  explanationState?: "not_requested" | "loading" | "completed" | "error";
  san?: string;
  uci?: string;
  best_move_uci?: string;
  classification: "BRILLIANT" | "GREAT" | "BEST" | "EXCELLENT" | "GOOD" | "BOOK" | "INACCURACY" | "MISS" | "MISTAKE" | "BLUNDER" | string;
  eval_before: number;
  eval_after: number;
  eval_delta: number;
  ep_loss?: number;
  best_move: string;
  best_move_explanation: string;
  continuation: string[];
  continuation_san?: string;
  position_delta: PositionDelta;
  concepts_matched: ConceptMatch[];
  reasoning_chain: string[];
  explanation: string;
  lesson: string;
  explanation_source: "template" | "llm" | string;
  player_level?: string;
  eval_source?: "book" | "lichess" | "stockfish" | "local" | string;
  analysis_stage?: number;
  analysis_depth?: number;
  analysis_degraded?: boolean;
}

export function withMoveExplanation(base: MoveAnalysis, result: Pick<MoveAnalysis,
  "explanation" | "lesson" | "explanation_source" | "headline" | "because" | "line" | "story_type" | "confidence" | "warnings"
>): MoveAnalysis {
  return {
    ...base,
    explanation: result.explanation,
    lesson: result.lesson || base.lesson,
    explanation_source: result.explanation_source,
    headline: result.headline,
    because: result.because,
    line: result.line,
    story_type: result.story_type,
    confidence: result.confidence,
    warnings: result.warnings,
  };
}

export interface GameAnalysisSummary {
  total_blunders: number;
  total_mistakes: number;
  total_inaccuracies: number;
  key_moments: MoveAnalysis[];
  recurring_weaknesses: string[];
  opening_name?: string | null;
  opening_eco?: string | null;
}

export interface GameAnalysisResponse {
  game_id: string;
  moves: MoveAnalysis[];
  summary: GameAnalysisSummary;
}

export interface ChessComProfile {
  username: string;
  name?: string | null;
  avatar?: string | null;
  title?: string | null;
  country?: string | null;
  location?: string | null;
  followers: number;
  joined?: number | null;
  last_online?: number | null;
  is_streamer: boolean;
  url?: string | null;
}

export interface ChessComGame {
  uuid: string;
  url: string;
  pgn?: string | null;
  fen?: string | null;
  white: { username: string; rating?: number | null };
  black: { username: string; rating?: number | null };
  player_color?: "white" | "black" | null;
  player_result: "win" | "loss" | "draw" | "unknown";
  result?: string | null;
  winner?: string | null;
  time_control?: string | null;
  time_class?: string | null;
  rules?: string | null;
  rated: boolean;
  opening_name?: string | null;
  eco?: string | null;
  end_time?: number | null;
}

export interface ChessComStats {
  wins: number;
  losses: number;
  draws: number;
  unknown: number;
  win_rate?: number | null;
}

export type ChessTimeClass = "bullet" | "blitz" | "rapid" | "daily";

export type ChessComPlayerStats = Partial<Record<ChessTimeClass, {
  last?: { rating: number; date: number };
  best?: { rating: number; date: number };
  record?: { win: number; draw: number; loss: number };
}>>;

export interface ChessComGamesResponse {
  username: string;
  profile: ChessComProfile;
  games: ChessComGame[];
  synced_count: number;
  archived_count: number;
  cache_hit: boolean;
  year?: number | null;
  month?: number | null;
  stats: ChessComStats;
}

export function normalizeMoveAnalysis(move: MoveAnalysis | (MoveAnalysis & { san?: string; uci?: string })): MoveAnalysis {
  const source = move as MoveAnalysis & {
    san?: string;
    uci?: string;
    best_move_uci?: string;
  };
  return {
    ...source,
    move_san: source.move_san || source.san || "",
    move_uci: source.move_uci || source.uci || "",
    best_move: source.best_move || source.best_move_uci || "",
  };
}

export type StreamEvent =
  | { type: "move"; index: number; stage: number; move: MoveAnalysis }
  | { type: "done"; moves?: MoveAnalysis[]; summary: GameAnalysisSummary; opening_name?: string; opening_eco?: string }
  | { type: "error"; message?: string };

export function getApiBaseUrl(): string {
  if (typeof window !== "undefined") {
    const custom = localStorage.getItem("chess_api_url");
    if (custom && custom.trim()) return custom.trim().replace(/\/$/, "");

    if (process.env.NEXT_PUBLIC_API_URL) {
      return process.env.NEXT_PUBLIC_API_URL.replace(/\/$/, "");
    }

    const isLocalhost =
      window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1";
    if (isLocalhost) {
      return "http://localhost:8000";
    }

    // Default cloud production backend (Render)
    return "https://chess-inference-engine-1.onrender.com";
  }

  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export async function validateChessComProfile(username: string): Promise<ChessComProfile> {
  const normalized = username.trim().toLowerCase();
  const res = await requestWithRetry(`/chesscom/profile/${encodeURIComponent(normalized)}`, {
    method: "GET",
  }, 1, 20000);
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: "Could not validate this Chess.com profile." }));
    throw new Error(data.detail || "Could not validate this Chess.com profile.");
  }
  return res.json();
}

export async function syncChessComGames(
  username: string,
  limit: number | null = null,
  year?: number,
  month?: number,
  forceRefresh = false
): Promise<ChessComGamesResponse> {
  const res = await requestWithRetry("/chesscom/sync", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username: username.trim().toLowerCase(),
      limit,
      year: year ?? null,
      month: month ?? null,
      force_refresh: forceRefresh,
    }),
  }, 1, 60000);
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: "Could not synchronize recent games." }));
    throw new Error(data.detail || "Could not synchronize recent games.");
  }
  return res.json();
}

export async function getChessComPlayerStats(username: string): Promise<ChessComPlayerStats> {
  const res = await requestWithRetry(`/chesscom/stats/${encodeURIComponent(username.toLowerCase())}`, {
    method: "GET",
  }, 1, 20000);
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: "Could not load player statistics." }));
    throw new Error(data.detail || "Could not load player statistics.");
  }
  return res.json();
}

export async function getChessComYearGames(
  username: string,
  year: number,
  forceRefresh = false
): Promise<ChessComGamesResponse> {
  const normalized = username.trim().toLowerCase();
  const query = forceRefresh ? "?force_refresh=true" : "";
  const res = await requestWithRetry(`/chesscom/games/${encodeURIComponent(normalized)}/year/${year}${query}`, {
    method: "GET",
  }, 1, 60000);
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: "Could not load yearly rating history." }));
    throw new Error(data.detail || "Could not load yearly rating history.");
  }
  return res.json();
}

export async function getChessComGame(uuid: string): Promise<ChessComGame> {
  const res = await requestWithRetry(`/chesscom/game/${encodeURIComponent(uuid)}`, {
    method: "GET",
  }, 0, 20000);
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: "Game is no longer available." }));
    throw new Error(data.detail || "Game is no longer available.");
  }
  return res.json();
}

async function requestWithRetry(
  endpoint: string,
  options: RequestInit,
  retries: number = 2,
  timeoutMs: number = 60000
): Promise<Response> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${endpoint.startsWith("/") ? "" : "/"}${endpoint}`;

  let lastError: unknown = null;
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

      const onAbort = () => controller.abort();
      if (options.signal) {
        if (options.signal.aborted) {
          controller.abort();
        } else {
          options.signal.addEventListener("abort", onAbort, { once: true });
        }
      }

      const res = await fetch(url, {
        ...options,
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      if (options.signal) {
        options.signal.removeEventListener("abort", onAbort);
      }

      // If response is valid or client error (400, 422), don't retry, return immediately
      if (res.ok || res.status === 400 || res.status === 422) {
        return res;
      }

      // If 502/503/504 (e.g. Render server waking up), retry with backoff
      if (attempt < retries && (res.status >= 500 || res.status === 404)) {
        await new Promise((r) => setTimeout(r, 1500 * (attempt + 1)));
        continue;
      }
      return res;
    } catch (err: unknown) {
      lastError = err;
      if (attempt < retries) {
        await new Promise((r) => setTimeout(r, 1500 * (attempt + 1)));
      }
    }
  }

  // Friendly error message if backend is spinning up
  const errStr = lastError instanceof Error ? lastError.message : String(lastError);
  if (errStr.includes("abort") || errStr.includes("Failed to fetch") || errStr.includes("NetworkError")) {
    throw new Error(
      "Cannot connect to analysis backend server. If using cloud backend, it may be waking up (please retry in a few seconds), or ensure the local backend server is running on http://localhost:8000."
    );
  }
  throw lastError || new Error("Failed to communicate with analysis server");
}

export function toClientPosition(e: EngineEval, stage: 1 | 2) {
  return {
    fen: e.fen, depth: e.depth, cp: e.cp, mate: e.mate, best_move: e.bestMove, pv: e.pv.slice(0, 20),
    lines: e.lines.slice(0, 5).map((l) => ({ multipv: l.multipv, depth: l.depth, cp: l.cp, mate: l.mate, pv: l.pv.slice(0, 20) })),
    stage,
  };
}

export async function analyzeEvidenceGame(
  evidence: AnalysisEvidence
): Promise<ExplanationResponse> {
  const res = await requestWithRetry(
    "/analyze/evidence/game",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(evidence),
    },
    1,
    30000
  );

  if (!res.ok) {
    let detail = "Failed to analyze game evidence";
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {}
    throw new Error(detail);
  }

  return res.json();
}

export async function analyzeEvidenceMove(
  evidence: MoveEvidence,
  playerLevel: string = "intermediate",
  useLlm: boolean = false,
  apiKey?: string,
  userProvider: string = "gemini"
): Promise<MoveExplanationItem> {
  const res = await requestWithRetry(
    "/analyze/evidence/move",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        schema_version: "1.0",
        move_evidence: evidence,
        player_level: playerLevel,
        use_llm: useLlm,
        api_key: apiKey,
        user_provider: userProvider,
      }),
    },
    0,
    30000
  );

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || "Failed to analyze move evidence");
  }

  return res.json();
}

export async function explainEvidenceMove(
  evidence: MoveEvidence,
  playerLevel: string = "intermediate",
  apiKey?: string,
  userProvider: string = "gemini",
  signal?: AbortSignal,
  classificationOverride?: string
): Promise<MoveExplanationItem> {
  const threat = evidence.threat ?? await probeThreat(evidence.fen_before, signal);
  if (signal?.aborted) throw new DOMException("Explanation cancelled", "AbortError");
  const res = await requestWithRetry(
    "/analyze/evidence/explain",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal,
      body: JSON.stringify({
        schema_version: "1.0",
        move_evidence: { ...evidence, threat },
        player_level: playerLevel,
        api_key: apiKey,
        user_provider: userProvider,
        classification_override: classificationOverride,
      }),
    },
    0,
    30000
  );

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || "Failed to explain move evidence");
  }

  return res.json();
}

export async function analyzeGameWithEvals(
  pgn: string,
  positionsOrLevel: PositionEval[] | string,
  maybePositions?: PositionEval[]
): Promise<GameAnalysisResponse> {
  const positions = Array.isArray(positionsOrLevel) ? positionsOrLevel : (maybePositions || []);

  // Prefer canonical versioned evidence pipeline
  try {
    const evidence = buildAnalysisEvidence(pgn, positions);
    const result = await analyzeEvidenceGame(evidence);
    const normalized = result as unknown as ExplanationResponse;
    return {
      game_id: normalized.game_id,
      summary: normalized.summary as unknown as GameAnalysisSummary,
      moves: normalized.moves.map((move, index) => normalizeMoveAnalysis({
        ...move,
        move_san: move.san,
        move_uci: move.uci,
        best_move_explanation: move.classification_reason,
        continuation: evidence.moves[index]?.eval_before.pv || [],
        classificationStatus: "completed",
        analysis_depth: evidence.moves[index]?.eval_before.depth,
        analysis_stage: evidence.moves[index]?.stage,
        eval_source: "client",
      })),
    };
  } catch {
    // Seamless fallback to legacy /analyze/game/evals adapter
    const res = await requestWithRetry(
      "/analyze/game/evals",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          pgn,
          positions: positions.map((p) => toClientPosition(p, p.stage)),
        }),
      },
      1,
      30000
    );

    if (!res.ok) {
      let detail = "Failed to analyze game with evals";
      try {
        const data = await res.json();
        detail = data.detail || detail;
      } catch {}
      throw new Error(detail);
    }

    const fallback = await res.json();
    return {
      ...fallback,
      moves: (fallback.moves || []).map((move: MoveAnalysis) => normalizeMoveAnalysis(move)),
    };
  }
}

export async function analyzeMove(
  fenBefore: string,
  move: string,
  playerLevel?: string,
  useLlm?: boolean,
  apiKey?: string,
  userProvider?: string,
  tier?: "quick" | "deep",
  signal?: AbortSignal,
  clientEvals?: { before: ReturnType<typeof toClientPosition>; after: ReturnType<typeof toClientPosition> }
): Promise<MoveAnalysis>;
export async function analyzeMove(
  fenBefore: string,
  move: string,
  playerLevel?: string,
  useLlm?: boolean,
  apiKey?: string,
  userProvider?: string,
  signal?: AbortSignal
): Promise<MoveAnalysis>;
export async function analyzeMove(
  fenBefore: string,
  move: string,
  playerLevel?: string,
  useLlm?: boolean,
  signal?: AbortSignal
): Promise<MoveAnalysis>;
export async function analyzeMove(
  fenBefore: string,
  move: string,
  playerLevel: string = "intermediate",
  useLlm: boolean = false,
  apiKeyOrSignal?: string | AbortSignal,
  userProvider: string = "gemini",
  tierOrSignal: "quick" | "deep" | AbortSignal = "deep",
  maybeSignal?: AbortSignal,
  clientEvals?: { before: ReturnType<typeof toClientPosition>; after: ReturnType<typeof toClientPosition> }
): Promise<MoveAnalysis> {
  let apiKey: string | undefined = undefined;
  let signal: AbortSignal | undefined = undefined;
  let tier: "quick" | "deep" = "deep";

  if (apiKeyOrSignal instanceof AbortSignal) {
    signal = apiKeyOrSignal;
  } else {
    apiKey = apiKeyOrSignal;
  }

  if (tierOrSignal instanceof AbortSignal) {
    signal = tierOrSignal;
  } else if (tierOrSignal === "quick" || tierOrSignal === "deep") {
    tier = tierOrSignal;
  }

  if (maybeSignal instanceof AbortSignal) {
    signal = maybeSignal;
  }

  const payload: Record<string, unknown> = {
    fen_before: fenBefore,
    move: move,
    player_level: playerLevel,
    use_llm: useLlm,
    api_key: apiKey,
    user_provider: userProvider,
    tier: tier,
  };

  if (clientEvals) {
    payload.eval_before = clientEvals.before;
    payload.eval_after = clientEvals.after;
  }

  const res = await requestWithRetry(
    "/analyze/move",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal,
      body: JSON.stringify(payload),
    },
    0,
    120000
  );

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || "Failed to analyze move");
  }

  return res.json();
}

export async function streamGame(
  pgn: string,
  onEvent: (e: StreamEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  // Safe client adapter for backward compatibility with streaming consumers
  try {
    const res = await analyzeGame(pgn);
    if (signal?.aborted) return;
    onEvent({ type: "done", moves: res.moves, summary: res.summary });
  } catch (err: unknown) {
    if (signal?.aborted) return;
    onEvent({ type: "error", message: err instanceof Error ? err.message : "Analysis failed" });
  }
}

export async function explainMove(
  moveAnalysis: MoveAnalysis,
  fen_before: string,
  arg3?: string,
  arg4?: string,
  arg5?: string | AbortSignal,
  arg6?: AbortSignal
): Promise<MoveAnalysis> {
  let apiKey: string | undefined = undefined;
  let user_provider = "gemini";
  let signal: AbortSignal | undefined = undefined;

  if (arg3 === "beginner" || arg3 === "intermediate" || arg3 === "advanced") {
    apiKey = arg4;
    user_provider = typeof arg5 === "string" ? arg5 : "gemini";
    signal = arg5 instanceof AbortSignal ? arg5 : arg6;
  } else {
    apiKey = arg3;
    user_provider = typeof arg4 === "string" ? arg4 : "gemini";
    signal = arg5 instanceof AbortSignal ? arg5 : undefined;
  }

  const res = await requestWithRetry(
    "/analyze/explain",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal,
      body: JSON.stringify({
        fen_before,
        move: moveAnalysis.move_san || moveAnalysis.move_uci,
        eval_before: typeof moveAnalysis.eval_before === "number" ? moveAnalysis.eval_before : 0.0,
        eval_after: typeof moveAnalysis.eval_after === "number" ? moveAnalysis.eval_after : 0.0,
        best_move: (moveAnalysis.best_move || "").slice(0, 30),
        pv: (moveAnalysis.continuation || []).slice(0, 20),
        analysis_stage: moveAnalysis.analysis_stage ?? 1,
        analysis_depth: moveAnalysis.analysis_depth ?? 0,
        api_key: apiKey,
        user_provider,
        classification_override: moveAnalysis.classification,
      }),
    },
    0,
    30000
  );

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || "Failed to explain move");
  }

  return res.json();
}

export async function analyzeFast(
  pgn: string
): Promise<GameAnalysisResponse> {
  const res = await requestWithRetry(
    "/analyze/fast",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        pgn: pgn,
      }),
    },
    1,
    60000
  );

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || "Failed to analyze game with fast engine");
  }

  return res.json();
}

export async function analyzeGame(
  pgn: string,
  useLlm: boolean = false,
  apiKey?: string,
  userProvider: string = "gemini"
): Promise<GameAnalysisResponse> {
  const res = await requestWithRetry(
    "/analyze/game",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        pgn: pgn,
        use_llm: useLlm,
        api_key: apiKey,
        user_provider: userProvider,
      }),
    },
    0,
    300000
  );

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || "Failed to analyze game");
  }

  return res.json();
}
