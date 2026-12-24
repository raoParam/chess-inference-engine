"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { parsePgn, scanGame, FAST_PRESET, buildAnalysisEvidence, type PositionEval, type ScanProgress } from "@/lib/engine/gameAnalysis";
import { StockfishEngine } from "@/lib/engine/stockfishEngine";
import { analyzeGameWithEvals, normalizeMoveAnalysis, toUserFriendlyError, type GameAnalysisResponse } from "@/lib/api";
import {
  ANALYSIS_SCHEMA_VERSION,
  fingerprintPgn,
  getAnalysis,
  putAnalysis,
  beginActiveRun,
  endActiveRun,
  type StoredChessAnalysis,
} from "@/lib/analysisStorage";
import type { AnalysisEvidence } from "@/lib/types/evidence";
import { recordLearningActivity } from "@/lib/streak/learningStreak";

export type GameAnalysisStage =
  | "idle"
  | "loading"
  | "validating"
  | "initializing"
  | "analyzing"
  | "coaching"
  | "saving"
  | "complete"
  | "failed";

export interface GameAnalysisProgress {
  stage: GameAnalysisStage;
  status: string;
  positionProgress?: ScanProgress | null;
  depth?: number;
  percentage?: number;
}

export function useChessComGameAnalysis(
  gameUuid: string | null,
  pgn: string | null,
  options?: { multipv?: number; movetimeMs?: number; useLlm?: boolean }
) {
  const [progress, setProgress] = useState<GameAnalysisProgress>({
    stage: "idle",
    status: "",
  });
  const [analysis, setAnalysis] = useState<GameAnalysisResponse | null>(null);
  const [evidence, setEvidence] = useState<AnalysisEvidence | null>(null);
  const [error, setError] = useState<string | null>(null);
  const runRef = useRef<AbortController | null>(null);
  const runKeyRef = useRef<string | null>(null);

  const run = useCallback(async (force = false) => {
    if (!gameUuid || !pgn) {
      setProgress({ stage: "failed", status: "This game has no available PGN." });
      setError("This game has no available PGN.");
      return null;
    }

    setProgress({ stage: "loading", status: "Loading game and checking saved analysis…" });
    setError(null);

    let fingerprint: string;
    try {
      const parsed = parsePgn(pgn);
      if (parsed.sans.length === 0) throw new Error("No legal moves");
      fingerprint = await fingerprintPgn(pgn);
    } catch {
      setProgress({ stage: "failed", status: "The PGN could not be parsed." });
      setError("The PGN could not be parsed.");
      return null;
    }

    const cachedBefore = await getAnalysis(gameUuid, fingerprint);
    const cached = force ? null : cachedBefore;
    if (cached?.status === "completed" && cached.analysis) {
      if (cached.schemaVersion === ANALYSIS_SCHEMA_VERSION) {
        const restored = { ...cached.analysis, moves: cached.analysis.moves.map(normalizeMoveAnalysis) };
        setAnalysis(restored);
        setEvidence(cached.evidence || null);
        setProgress({ stage: "complete", status: "Saved analysis loaded." });
        return restored;
      }
    }

    if (!beginActiveRun(gameUuid, fingerprint)) return null;
    runKeyRef.current = `${gameUuid}:${fingerprint}`;
    const controller = new AbortController();
    runRef.current = controller;
    let engine: StockfishEngine | null = null;

    const multipv = Math.min(3, Math.max(1, options?.multipv || 2));
    const movetimeMs = options?.movetimeMs || FAST_PRESET.fastMs;
    const config = {
      preset: "fast" as const,
      multipv,
      movetimeMs,
      useLlm: options?.useLlm ?? true,
    };
    let startRecord: StoredChessAnalysis = {
      id: `${gameUuid}:${fingerprint}`,
      gameUuid,
      pgnFingerprint: fingerprint,
      schemaVersion: ANALYSIS_SCHEMA_VERSION,
      config,
      status: "analyzing",
      startedAt: Date.now(),
    };
    if (!force) {
      await putAnalysis(startRecord);
    } else {
      // Re-analysis remains transient until successful; keep the last successful
      // IndexedDB record available for failure recovery.
    }

    try {
      setProgress({ stage: "validating", status: "PGN validated." });
      const parsed = parsePgn(pgn);

      setProgress({ stage: "initializing", status: "Initializing browser Stockfish…" });
      engine = new StockfishEngine("lite", 16);

      let latestEval: PositionEval[] | null = null;
      setProgress({ stage: "analyzing", status: "Analyzing positions…" });
      const cancel = { get cancelled() { return controller.signal.aborted; } };
      const evals = await scanGame(
        engine,
        parsed.fens,
        FAST_PRESET,
        (positionProgress) => {
          if (controller.signal.aborted) return;
          const percentage = positionProgress.total
            ? Math.round((positionProgress.done / positionProgress.total) * 100)
            : undefined;
          setProgress({
            stage: "analyzing",
            status: positionProgress.phase === 1
              ? `Analyzing position ${positionProgress.done} of ${positionProgress.total}`
              : `Deepening critical positions ${positionProgress.done} of ${positionProgress.total}`,
            positionProgress,
            percentage,
          });
        },
        cancel,
        parsed.ucis
      );
      latestEval = evals;
      if (controller.signal.aborted) return null;

      setProgress({ stage: "coaching", status: "Classifying game moves…" });
      const result = await analyzeGameWithEvals(pgn, latestEval);
      if (controller.signal.aborted) return null;

      setProgress({ stage: "saving", status: "Saving completed analysis…" });
      const evidence = buildAnalysisEvidence(pgn, latestEval);
      const completed: StoredChessAnalysis = {
        ...startRecord,
        status: "completed",
        analysis: result,
        evidence,
        completedAt: Date.now(),
      };
      await putAnalysis(completed);

      setAnalysis(result);
      setEvidence(evidence);
      setProgress({ stage: "complete", status: "Analysis complete." });
      void recordLearningActivity("game_review", gameUuid);
      return result;
    } catch (err) {
      if (controller.signal.aborted) return null;
      const message = toUserFriendlyError(err, "Analysis couldn't be completed right now. Please try again.");
      if (cachedBefore?.status === "completed" && cachedBefore.analysis) {
        await putAnalysis(cachedBefore);
      } else {
        await putAnalysis({
          ...startRecord,
          status: "failed",
          completedAt: Date.now(),
          error: message,
        });
      }
      setProgress({ stage: "failed", status: "Analysis failed." });
      setError(message);
      return null;
    } finally {
      engine?.terminate();
      endActiveRun(gameUuid, fingerprint);
      runKeyRef.current = null;
      runRef.current = null;
    }
  }, [gameUuid, pgn]);

  const cancel = useCallback(() => {
    runRef.current?.abort();
  }, []);

  useEffect(() => () => cancel(), [cancel]);

  return { analysis, evidence, progress, error, run, cancel };
}
