"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Chess } from "chess.js";
import {
  explainEvidenceMove,
  toUserFriendlyError,
  UserFacingError,
  withMoveExplanation,
  type MoveAnalysis,
} from "@/lib/api";
import type { AnalysisEvidence, MoveEvidence, PositionEvalEvidence, MoveExplanationItem } from "@/lib/types/evidence";
import { cacheMoveExplanation, fingerprintPgn } from "@/lib/analysisStorage";

export type MoveExplanationState = "idle" | "loading" | "completed" | "error";

interface Options {
  pgn: string | null;
  moves: MoveAnalysis[];
  evidence?: AnalysisEvidence | null;
  gameUuid?: string | null;
  playerLevel?: string;
  apiKey?: string;
  userProvider?: string;
}

function evidenceForMove(
  pgn: string,
  moves: MoveAnalysis[],
  evidence: AnalysisEvidence | null | undefined,
  index: number
): MoveEvidence | null {
  const stored = evidence?.moves?.find((item) => item.index === index);
  if (stored) return stored;

  const move = moves[index];
  if (!move) return null;

  const chess = new Chess();
  try {
    if (pgn) chess.loadPgn(pgn);
  } catch {
    return null;
  }

  const history = chess.history({ verbose: true });
  const replay = new Chess(chess.getHeaders().FEN || undefined);
  for (let i = 0; i <= index && i < history.length; i++) {
    if (i === index) {
      const before = replay.fen();
      const played = replay.move(history[i].san);
      if (!played) return null;
      const evalBefore = {
        score_cp: Math.round((moves[index].eval_before || 0) * 100),
        mate_in: null,
        depth: moves[index].analysis_depth || 0,
        best_move_uci: moves[index].best_move || "",
        pv: moves[index].continuation?.slice(0, 20) || [],
        alt_lines: [],
      } satisfies PositionEvalEvidence;
      const evalAfter = {
        score_cp: Math.round((moves[index].eval_after || 0) * 100),
        mate_in: null,
        depth: moves[index].analysis_depth || 0,
        best_move_uci: "",
        pv: [],
        alt_lines: [],
      } satisfies PositionEvalEvidence;
      return {
        index,
        turn: before.split(" ")[1] === "b" ? "b" : "w",
        san: move.move_san || history[i].san,
        uci: move.move_uci || `${history[i].from}${history[i].to}${history[i].promotion || ""}`,
        fen_before: before,
        fen_after: replay.fen(),
        eval_before: evalBefore,
        eval_after: evalAfter,
        stage: moves[index].analysis_stage === 2 ? 2 : 1,
      };
    }
    replay.move(history[i].san);
  }
  return null;
}

export function useMoveExplanation({
  pgn,
  moves,
  evidence,
  gameUuid,
  playerLevel = "intermediate",
  apiKey,
  userProvider = "gemini",
}: Options) {
  const [states, setStates] = useState<Record<number, MoveExplanationState>>({});
  const [errors, setErrors] = useState<Record<number, string>>({});
  const [explainedMoves, setExplainedMoves] = useState<Record<number, MoveAnalysis>>({});
  const inFlight = useRef<Set<number>>(new Set());

  useEffect(() => {
    const restored: Record<number, MoveAnalysis> = {};
    moves.forEach((move, index) => {
      if (move.explanation && move.story_type) {
        restored[index] = move;
        setStates((current) => ({ ...current, [index]: "completed" }));
      }
    });
    setExplainedMoves((current) => ({ ...restored, ...current }));
  }, [moves]);

  const mergedMoves = useMemo(
    () => moves.map((move, index) => {
      const explained = explainedMoves[index];
      if (!explained || explained.move_uci !== move.move_uci ||
          explained.eval_before !== move.eval_before || explained.eval_after !== move.eval_after) return move;
      return withMoveExplanation(move, explained);
    }),
    [moves, explainedMoves]
  );

  const requestExplanation = useCallback(async (index: number): Promise<boolean> => {
    if (!pgn) {
      setStates((current) => ({ ...current, [index]: "error" }));
      setErrors((current) => ({ ...current, [index]: "Move evidence is unavailable." }));
      return false;
    }
    if (inFlight.current.has(index)) return true;
    if (mergedMoves[index]?.story_type && mergedMoves[index]?.explanation) return true;
    if (!moves[index]?.classification || moves[index].classificationStatus === "pending") return false;

    const moveEvidence = evidenceForMove(pgn, moves, evidence, index);
    if (!moveEvidence) {
      setStates((current) => ({ ...current, [index]: "error" }));
      setErrors((current) => ({ ...current, [index]: "Evidence for this move is not ready." }));
      return false;
    }

    inFlight.current.add(index);
    setStates((current) => ({ ...current, [index]: "loading" }));
    setErrors((current) => {
      const next = { ...current };
      delete next[index];
      return next;
    });

    try {
      const result: MoveExplanationItem = await explainEvidenceMove(
        moveEvidence,
        playerLevel,
        apiKey,
        userProvider,
        undefined,
        moves[index].classification
      );
      if (!result.explanation) throw new UserFacingError("No coaching explanation is available for this move yet.");

      const base = moves[index];
      const updated: MoveAnalysis = {
        ...withMoveExplanation(base, result),
        explanationState: "completed",
        reasoning_chain: result.reasoning_chain?.length ? result.reasoning_chain : base.reasoning_chain,
      };
      setExplainedMoves((current) => ({ ...current, [index]: updated }));
      setStates((current) => ({ ...current, [index]: "completed" }));

      if (gameUuid) {
        const fingerprint = await fingerprintPgn(pgn);
        await cacheMoveExplanation(gameUuid, fingerprint, index, updated);
      }
      return true;
    } catch (err) {
      const message = toUserFriendlyError(err, "Could not generate a coaching explanation right now. Please try again.");
      setStates((current) => ({ ...current, [index]: "error" }));
      setErrors((current) => ({ ...current, [index]: message }));
      return false;
    } finally {
      inFlight.current.delete(index);
    }
  }, [pgn, moves, evidence, mergedMoves, gameUuid, playerLevel, apiKey, userProvider]);

  const requestDebug = useCallback(async (index: number) => {
    const item = evidenceForMove(pgn || "", moves, evidence, index);
    if (!item) throw new Error("Move evidence unavailable");
    return (await explainEvidenceMove(item, playerLevel, apiKey, userProvider, undefined, moves[index].classification, true)).debug;
  }, [pgn, moves, evidence, playerLevel, apiKey, userProvider]);

  return {
    requestDebug,
    moves: mergedMoves,
    states,
    errors,
    requestExplanation,
  };
}
