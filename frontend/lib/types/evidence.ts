/**
 * Versioned Analysis Evidence and Explanation Response Types (v1.0)
 *
 * Enforces the strict contract where Stockfish 19 Lite WASM calculations
 * execute exclusively in the client browser, and structured move evidence
 * is transmitted to the inference engine backend.
 */

import type { PositionDelta, ConceptMatch } from "@/lib/api";

export interface EngineCandidateLine {
  multipv: number;
  depth: number;
  score_cp?: number | null;
  mate_in?: number | null;
  best_move_uci: string;
  best_move_san?: string;
  pv: string[];
}

export interface PositionEvalEvidence {
  score_cp?: number | null;
  mate_in?: number | null;
  depth: number;
  best_move_uci: string;
  best_move_san?: string;
  pv: string[];
  alt_lines?: EngineCandidateLine[];
  played_line?: EngineCandidateLine;
}

export interface MoveEvidence {
  index: number;
  turn: "w" | "b";
  san: string;
  uci: string;
  fen_before: string;
  fen_after: string;
  eval_before: PositionEvalEvidence;
  eval_after: PositionEvalEvidence;
  time_spent_ms?: number;
  stage: 1 | 2;
  history_uci?: string[];
  player_rating?: number;
  threat?: ThreatEvidence;
}

export interface ThreatEvidence {
  fen: string;
  line: { cp: number | null; mate: number | null; depth: number; pv: string[] };
}

export interface ExplanationDetails {
  headline?: string;
  because?: string;
  line?: string;
  story_type?: "TACTICAL" | "STATIC" | "UNEXPLAINED" | "NONE" | null;
  confidence?: number | null;
  warnings?: string[];
}

export interface AnalysisEvidence {
  schema_version: "1.0";
  client_engine: {
    name: string;
    version: string;
    build: "wasm-single-threaded";
    hash_mb: number;
    total_time_ms: number;
  };
  game_metadata?: {
    event?: string;
    site?: string;
    date?: string;
    white?: string;
    black?: string;
    result?: string;
    opening_name?: string;
    opening_eco?: string;
  };
  moves: MoveEvidence[];
}

export interface MoveExplanationItem extends ExplanationDetails {
  debug?: Record<string, unknown> | null;
  index: number;
  san: string;
  uci: string;
  fen_before: string;
  fen_after: string;
  classification: string;
  classification_reason: string;
  eval_before: number;
  eval_after: number;
  eval_delta: number;
  ep_loss: number;
  best_move: string;
  best_move_uci: string;
  continuation_san: string;
  position_delta: PositionDelta;
  concepts_matched: ConceptMatch[];
  reasoning_chain: string[];
  explanation: string;
  lesson: string;
  explanation_source: "" | "book" | "template" | "llm";
  rate_limited?: boolean;
  llm_metadata?: Record<string, string>;
}

export interface ExplanationResponse {
  schema_version: "1.0";
  game_id: string;
  summary: {
    total_blunders: number;
    total_mistakes: number;
    total_inaccuracies: number;
    key_moments: any[];
    recurring_weaknesses: string[];
    opening_name?: string;
    opening_eco?: string;
  };
  moves: MoveExplanationItem[];
  opening_name?: string;
  opening_eco?: string;
}
