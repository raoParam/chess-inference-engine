/**
 * API Client for Chess Inferential Engine
 */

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

export interface MoveAnalysis {
  move_san: string;
  move_uci: string;
  classification: "BRILLIANT" | "GREAT" | "BEST" | "GOOD" | "INACCURACY" | "MISTAKE" | "BLUNDER" | string;
  eval_before: number;
  eval_after: number;
  eval_delta: number;
  best_move: string;
  best_move_explanation: string;
  continuation: string[];
  position_delta: PositionDelta;
  concepts_matched: ConceptMatch[];
  reasoning_chain: string[];
  explanation: string;
  lesson: string;
  explanation_source: "template" | "llm" | string;
  player_level: "beginner" | "intermediate" | "advanced" | string;
}

export interface GameAnalysisSummary {
  total_blunders: number;
  total_mistakes: number;
  total_inaccuracies: number;
  key_moments: MoveAnalysis[];
  recurring_weaknesses: string[];
}

export interface GameAnalysisResponse {
  game_id: string;
  moves: MoveAnalysis[];
  summary: GameAnalysisSummary;
}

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

      const res = await fetch(url, {
        ...options,
        signal: controller.signal,
      });
      clearTimeout(timeoutId);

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

export async function analyzeMove(
  fenBefore: string,
  move: string,
  playerLevel: string = "intermediate",
  useLlm: boolean = false,
  apiKey?: string,
  userProvider: string = "gemini"
): Promise<MoveAnalysis> {
  const res = await requestWithRetry(
    "/analyze/move",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        fen_before: fenBefore,
        move: move,
        player_level: playerLevel,
        use_llm: useLlm,
        api_key: apiKey,
        user_provider: userProvider,
      }),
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

export async function analyzeFast(
  pgn: string,
  playerLevel: string = "intermediate"
): Promise<GameAnalysisResponse> {
  const res = await requestWithRetry(
    "/analyze/fast",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        pgn: pgn,
        player_level: playerLevel,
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
  playerLevel: string = "intermediate",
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
        player_level: playerLevel,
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


