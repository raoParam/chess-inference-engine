"use client";

import { useState, useCallback, useRef, useEffect } from "react";
import { Chess } from "chess.js";
import { MoveAnalysis, analyzeEvidenceMove, explainEvidenceMove, normalizeMoveAnalysis } from "../api";
import { getSharedEngine } from "../engine/shared";
import { playMoveSound } from "../audio";
import type { MoveEvidence } from "../types/evidence";
import { analyzePlayedPosition, analyzePosition, toPositionEvalEvidence } from "../engine/gameAnalysis";

interface UseExploreModeOptions {
  boardPosition: string;
  apiKey?: string;
  userProvider?: string;
}

export function useExploreMode({ boardPosition, apiKey, userProvider }: UseExploreModeOptions) {
  const [exploreMode, setExploreMode] = useState<boolean>(false);
  const [exploreFen, setExploreFen] = useState<string | null>(null);
  const [exploreResult, setExploreResult] = useState<MoveAnalysis | null>(null);
  const [exploreLastMove, setExploreLastMove] = useState<{ from: string; to: string } | undefined>(undefined);
  const [exploreLoading, setExploreLoading] = useState<"quick" | "deep" | null>(null);
  const [exploreBaseFen, setExploreBaseFen] = useState<string | null>(null);
  const [exploreExplain, setExploreExplain] = useState<"idle" | "loading" | "done" | "failed">("idle");
  const [exploreEvidence, setExploreEvidence] = useState<MoveEvidence | null>(null);

  const exploreReqRef = useRef(0);
  const exploreAbortRef = useRef<AbortController | null>(null);

  const liveFen = exploreMode ? (exploreFen || boardPosition) : boardPosition;

  useEffect(() => {
    return () => {
      exploreAbortRef.current?.abort();
    };
  }, []);

  const exitExploreMode = useCallback(() => {
    getSharedEngine().stop();
    exploreReqRef.current++;
    exploreAbortRef.current?.abort();
    setExploreLoading(null);
    setExploreMode(false);
    setExploreFen(null);
    setExploreResult(null);
    setExploreLastMove(undefined);
    setExploreExplain("idle");
    setExploreEvidence(null);
  }, []);

  const handleExploreMove = useCallback(
    (
      sourceSquare: string,
      targetSquare: string,
      promotion: "q" | "r" | "b" | "n" = "q"
    ): boolean => {
      try {
        const currentFen = liveFen;
        const tempGame = new Chess(currentFen === "start" ? undefined : currentFen);

        const pieceOnSource = tempGame.get(sourceSquare as any);
        const isPromotion =
          pieceOnSource?.type === "p" &&
          ((pieceOnSource.color === "w" && targetSquare.endsWith("8")) ||
            (pieceOnSource.color === "b" && targetSquare.endsWith("1")));

        const move = tempGame.move({
          from: sourceSquare,
          to: targetSquare,
          promotion: isPromotion ? promotion : undefined,
        });

        if (!move) return false;

        const isCap = Boolean(move.captured);
        const isChkMate = tempGame.isCheckmate();
        const isChk = tempGame.inCheck() && !isChkMate;
        const isCastle = move.san.startsWith("O-O");
        playMoveSound(isCap, isChk, isChkMate, isCastle);

        if (!exploreMode) setExploreMode(true);
        setExploreBaseFen(currentFen);
        setExploreExplain("idle");

        const newFen = tempGame.fen();
        setExploreFen(newFen);
        setExploreLastMove({ from: sourceSquare, to: targetSquare });

        const id = ++exploreReqRef.current;
        exploreAbortRef.current?.abort();
        const ctrl = new AbortController();
        exploreAbortRef.current = ctrl;
        setExploreResult(null);
        setExploreEvidence(null);
        setExploreLoading("deep");
        const engine = getSharedEngine();
        engine.stop();

        const run = async (ms: number, stage: 1 | 2) => {
          const before = await analyzePlayedPosition(engine, currentFen, move.from + move.to + (move.promotion || ""), stage, {
            movetimeMs: ms,
            multipv: 3,
            isStale: () => id !== exploreReqRef.current,
          });
          if (id !== exploreReqRef.current) return;
          const after = await analyzePosition(engine, newFen, {
            movetimeMs: ms,
            multipv: 3,
            isStale: () => id !== exploreReqRef.current,
          });
          if (id !== exploreReqRef.current) return;
          const evidence: MoveEvidence = {
            index: 0,
            turn: currentFen.split(" ")[1] === "b" ? "b" : "w",
            san: move.san,
            uci: move.from + move.to + (move.promotion || ""),
            fen_before: currentFen,
            fen_after: newFen,
            eval_before: toPositionEvalEvidence({ ...before, stage }),
            eval_after: toPositionEvalEvidence({ ...after, stage }),
            stage,
          };
          const res = await analyzeEvidenceMove(evidence, "intermediate", false);
          if (id !== exploreReqRef.current) return;
          setExploreEvidence(evidence);
          setExploreResult(normalizeMoveAnalysis({
            ...res, move_san: res.san, move_uci: res.uci,
            best_move_explanation: res.classification_reason,
            continuation: evidence.eval_before.pv,
            classificationStatus: "completed",
          }));
        };

        run(1500, 2)
          .catch(() => {
            if (id !== exploreReqRef.current) return;
            setExploreResult(null);
          })
          .finally(() => {
            if (id === exploreReqRef.current) setExploreLoading(null);
          });

        return true;
      } catch {
        return false;
      }
    },
    [liveFen, exploreMode, apiKey, userProvider]
  );

  const explainExplored = useCallback(async () => {
    if (!exploreResult || !exploreBaseFen || !exploreEvidence) {
      setExploreExplain("failed");
      return;
    }
    const id = exploreReqRef.current;
    setExploreExplain("loading");
    try {
      const res = await explainEvidenceMove(
        exploreEvidence,
        "intermediate",
        apiKey || undefined,
        userProvider,
        undefined,
        exploreResult.classification
      );
      if (id !== exploreReqRef.current) return;
      if (res && res.explanation) {
        setExploreResult((prev) =>
          prev
            ? {
                ...prev,
                explanation: res.explanation,
                lesson: res.lesson || prev.lesson,
                explanation_source: res.explanation_source || "llm",
              }
            : prev
        );
        setExploreExplain("done");
      } else {
        setExploreExplain("failed");
      }
    } catch {
      if (id === exploreReqRef.current) setExploreExplain("failed");
    }
  }, [exploreResult, exploreBaseFen, exploreEvidence, apiKey, userProvider]);

  return {
    exploreMode,
    exploreFen,
    exploreResult,
    exploreLastMove,
    exploreLoading,
    exploreBaseFen,
    exploreExplain,
    exploreEvidence,
    liveFen,
    exitExploreMode,
    handleExploreMove,
    explainExplored,
  };
}
