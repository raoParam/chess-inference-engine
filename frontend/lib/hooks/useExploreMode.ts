"use client";

import { useState, useCallback, useRef, useEffect, useMemo } from "react";
import { Chess } from "chess.js";
import { MoveAnalysis, analyzeEvidenceMove, explainEvidenceMove, normalizeMoveAnalysis, withMoveExplanation } from "../api";
import { StockfishEngine } from "../engine/stockfishEngine";
import type { MoveEvidence } from "../types/evidence";
import { analyzePlayedPosition, analyzePosition, toPositionEvalEvidence } from "../engine/gameAnalysis";

export interface VariationMove {
  id: string;
  parentId: string | null;
  rootIndex: number;
  beforeFen: string;
  afterFen: string;
  san: string;
  uci: string;
  status: "pending" | "analyzing" | "completed" | "failed";
  result?: MoveAnalysis;
  evidence?: MoveEvidence;
  explainState?: "idle" | "loading" | "done" | "failed";
}

interface UseExploreModeOptions {
  boardPosition: string;
  selectedMoveIndex: number;
  mainline: MoveAnalysis[];
  apiKey?: string;
  userProvider?: string;
}

export function useExploreMode({ boardPosition, selectedMoveIndex, mainline, apiKey, userProvider }: UseExploreModeOptions) {
  const [variations, setVariations] = useState<VariationMove[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const sequence = useRef(0);
  const generation = useRef(0);
  const queue = useRef<Promise<void>>(Promise.resolve());
  const engineRef = useRef<StockfishEngine | null>(null);

  const byId = useMemo(() => new Map(variations.map(node => [node.id, node])), [variations]);
  const activeVariation = activeId ? byId.get(activeId) : undefined;
  const exploreMode = Boolean(activeVariation);
  const liveFen = activeVariation?.afterFen || boardPosition;

  useEffect(() => () => {
    generation.current++;
    engineRef.current?.terminate();
    engineRef.current = null;
  }, []);

  const exitExploreMode = useCallback(() => setActiveId(null), []);
  const selectVariation = useCallback((id: string) => setActiveId(id), []);
  const update = useCallback((id: string, changes: Partial<VariationMove>) => {
    setVariations(old => old.map(node => node.id === id ? { ...node, ...changes } : node));
  }, []);

  const variationLine = useMemo(() => {
    if (!activeVariation) return [];
    const line: VariationMove[] = [];
    let cursor: VariationMove | undefined = activeVariation;
    while (cursor) {
      line.unshift(cursor);
      cursor = cursor.parentId ? byId.get(cursor.parentId) : undefined;
    }
    let child = variations.find(node => node.parentId === activeVariation.id);
    while (child) {
      line.push(child);
      child = variations.find(node => node.parentId === child!.id);
    }
    return line;
  }, [activeVariation, byId, variations]);

  const navigateVariation = useCallback((step: -1 | 1) => {
    if (!activeVariation) return false;
    const index = variationLine.findIndex(node => node.id === activeVariation.id);
    const target = variationLine[index + step];
    if (target) setActiveId(target.id);
    else if (step === -1) setActiveId(null);
    return true;
  }, [activeVariation, variationLine]);

  const handleExploreMove = useCallback((sourceSquare: string, targetSquare: string, promotion: "q" | "r" | "b" | "n" = "q") => {
    try {
      const chess = new Chess(liveFen);
      const move = chess.move({ from: sourceSquare, to: targetSquare, promotion });
      const uci = move.from + move.to + (move.promotion || "");
      const parentId = activeVariation?.id || (selectedMoveIndex >= 0 ? `main:${selectedMoveIndex}` : null);
      const rootIndex = activeVariation?.rootIndex ?? selectedMoveIndex;
      const existing = variations.find(node => node.parentId === parentId && node.uci === uci);
      if (existing) {
        setActiveId(existing.id);
        return true;
      }
      const node: VariationMove = {
        id: `variation:${++sequence.current}`, parentId, rootIndex,
        beforeFen: liveFen, afterFen: chess.fen(), san: move.san, uci, status: "pending",
      };
      setVariations(old => [...old, node]);
      setActiveId(node.id);
      const history = [
        ...mainline.slice(0, rootIndex + 1).map(item => item.move_uci),
        ...variationLine.slice(0, variationLine.findIndex(item => item.id === activeVariation?.id) + 1).map(item => item.uci),
      ];
      const run = generation.current;
      const isStale = () => run !== generation.current;
      queue.current = queue.current.then(async () => {
        if (isStale()) return;
        update(node.id, { status: "analyzing" });
        try {
          const engine = engineRef.current ?? (engineRef.current = new StockfishEngine("lite", 16));
          const options = { movetimeMs: 1500, multipv: 3, isStale };
          const before = await analyzePlayedPosition(engine, node.beforeFen, node.uci, 2, options);
          if (isStale()) return;
          const after = await analyzePosition(engine, node.afterFen, options);
          if (isStale()) return;
          const evidence: MoveEvidence = {
            index: history.length, turn: node.beforeFen.split(" ")[1] === "b" ? "b" : "w",
            san: node.san, uci: node.uci, fen_before: node.beforeFen, fen_after: node.afterFen,
            eval_before: toPositionEvalEvidence(before),
            eval_after: toPositionEvalEvidence({ ...after, stage: 2 }),
            stage: 2, history_uci: history,
          };
          const result = await analyzeEvidenceMove(evidence, "intermediate", false);
          if (isStale()) return;
          update(node.id, {
            evidence, status: "completed",
            result: normalizeMoveAnalysis({ ...result, move_san: result.san, move_uci: result.uci,
              best_move_explanation: result.classification_reason, continuation: evidence.eval_before.pv, classificationStatus: "completed" }),
          });
        } catch {
          if (!isStale()) update(node.id, { status: "failed" });
        }
      });
      return true;
    } catch { return false; }
  }, [liveFen, activeVariation, selectedMoveIndex, variations, mainline, variationLine, update]);

  const explainExplored = useCallback(async () => {
    const node = activeVariation;
    if (!node?.result || !node.evidence || node.explainState === "loading") return;
    const run = generation.current;
    update(node.id, { explainState: "loading" });
    try {
      const res = await explainEvidenceMove(node.evidence, "intermediate", apiKey, userProvider, undefined, node.result.classification);
      if (run !== generation.current) return;
      if (!res.explanation) throw new Error("Missing explanation");
      update(node.id, {
        explainState: "done",
        result: withMoveExplanation(node.result, res),
      });
    } catch {
      if (run === generation.current) update(node.id, { explainState: "failed" });
    }
  }, [activeVariation, apiKey, userProvider, update]);

  const debugExplored = useCallback(async () => {
    if (!activeVariation?.evidence || !activeVariation.result) throw new Error("Move evidence unavailable");
    return (await explainEvidenceMove(activeVariation.evidence, "intermediate", apiKey, userProvider, undefined, activeVariation.result.classification, true)).debug;
  }, [activeVariation, apiKey, userProvider]);

  return {
    debugExplored,
    exploreMode,
    exploreResult: activeVariation?.result || null,
    exploreLastMove: activeVariation ? { from: activeVariation.uci.slice(0, 2), to: activeVariation.uci.slice(2, 4) } : undefined,
    exploreLoading: activeVariation?.status === "pending" || activeVariation?.status === "analyzing" ? "deep" : null,
    exploreExplain: activeVariation?.explainState || "idle",
    liveFen, exitExploreMode, handleExploreMove, explainExplored,
    variations, activeVariation, variationLine, selectVariation, navigateVariation,
  };
}
