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

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function analyzeMove(
  fenBefore: string,
  move: string,
  playerLevel: string = "intermediate",
  useLlm: boolean = false,
  apiKey?: string
): Promise<MoveAnalysis> {
  const res = await fetch(`${API_BASE_URL}/analyze/move`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      fen_before: fenBefore,
      move: move,
      player_level: playerLevel,
      use_llm: useLlm,
      api_key: apiKey,
    }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || "Failed to analyze move");
  }

  return res.json();
}

export async function analyzeFast(
  pgn: string,
  playerLevel: string = "intermediate",
  playerColor?: string
): Promise<GameAnalysisResponse> {
  const res = await fetch(`${API_BASE_URL}/analyze/fast`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      pgn: pgn,
      player_level: playerLevel,
      player_color: playerColor,
    }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || "Failed to analyze game with fast engine");
  }

  return res.json();
}

export async function analyzeGame(
  pgn: string,
  playerLevel: string = "intermediate",
  playerColor?: string,
  useLlm: boolean = false,
  apiKey?: string
): Promise<GameAnalysisResponse> {
  const res = await fetch(`${API_BASE_URL}/analyze/game`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      pgn: pgn,
      player_level: playerLevel,
      player_color: playerColor,
      use_llm: useLlm,
      api_key: apiKey,
    }),
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || "Failed to analyze game");
  }

  return res.json();
}

