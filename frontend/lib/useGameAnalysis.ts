"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Chess } from "chess.js";
import {
  GameAnalysisResponse,
  GameAnalysisSummary,
  MoveAnalysis,
  analyzeGameWithEvals,
  analyzeGame,
  explainEvidenceMove,
  normalizeMoveAnalysis,
} from "@/lib/api";
import type { MoveEvidence, PositionEvalEvidence } from "@/lib/types/evidence";
import { StockfishEngine } from "@/lib/engine/stockfishEngine";
import {
  parsePgn,
  scanGame,
  FAST_PRESET,
  PositionEval,
  ScanProgress,
} from "@/lib/engine/gameAnalysis";

export type StreamStatus = "idle" | "streaming" | "done" | "error";
export type ExplainState = "loading" | "done" | "failed";

interface Explanation {
  explanation: string;
  lesson?: string;
  explanation_source?: string;
}

interface Options {
  initial: GameAnalysisResponse;
  pgn: string | null;
  playerLevel?: string;
  useLlm: boolean;
  apiKey?: string;
  userProvider?: string;
  engineMode?: "browser" | "server";
}

function fenBefore(moves: MoveAnalysis[], index: number): string | null {
  const chess = new Chess();
  for (let i = 0; i < index; i++) {
    const m = moves[i];
    try {
      chess.move(m.move_san);
    } catch {
      try {
        chess.move({
          from: m.move_uci.slice(0, 2),
          to: m.move_uci.slice(2, 4),
          promotion: m.move_uci.length > 4 ? m.move_uci[4] : undefined,
        });
      } catch {
        return null;
      }
    }
  }
  return chess.fen();
}

function evidenceEval(
  score: number,
  depth: number,
  pv: string[],
  bestMove: string
): PositionEvalEvidence {
  const bestMoveUci = /^[a-h][1-8][a-h][1-8][qrbn]?$/.test(bestMove)
    ? bestMove
    : (pv[0] || "");
  return {
    score_cp: Math.round(score * 100),
    mate_in: null,
    depth,
    best_move_uci: bestMoveUci,
    pv: pv.slice(0, 20),
    alt_lines: [],
  };
}

function moveEvidence(moves: MoveAnalysis[], index: number): MoveEvidence | null {
  const move = moves[index];
  const before = fenBefore(moves, index);
  if (!move || !before) return null;

  const board = new Chess(before);
  try {
    const played = move.move_uci
      ? board.move({
          from: move.move_uci.slice(0, 2),
          to: move.move_uci.slice(2, 4),
          promotion: move.move_uci.length > 4 ? move.move_uci[4] : undefined,
        })
      : board.move(move.move_san);
    if (!played) return null;

    return {
      index,
      turn: before.split(" ")[1] === "b" ? "b" : "w",
      san: move.move_san,
      uci: move.move_uci,
      fen_before: before,
      fen_after: board.fen(),
      eval_before: evidenceEval(
        move.eval_before,
        move.analysis_depth ?? 0,
        move.continuation || [],
        move.best_move || ""
      ),
      eval_after: evidenceEval(
        move.eval_after,
        move.analysis_depth ?? 0,
        [],
        ""
      ),
      stage: move.analysis_stage === 2 ? 2 : 1,
    };
  } catch {
    return null;
  }
}

export function useGameAnalysis(opts: Options) {
  const { initial, pgn, useLlm, apiKey, userProvider, engineMode = "browser" } = opts;

  const [rawMoves, setRawMoves] = useState<MoveAnalysis[]>(() =>
    initial.moves.map((move) => normalizeMoveAnalysis(move))
  );
  const [summary, setSummary] = useState<GameAnalysisSummary>(initial.summary);
  const [status, setStatus] = useState<StreamStatus>("idle");
  const [scan, setScan] = useState<ScanProgress | null>(null);
  const [explanations, setExplanations] = useState<Record<number, Explanation>>({});
  const [explainState, setExplainState] = useState<Record<number, ExplainState>>({});

  const rawMovesRef = useRef<MoveAnalysis[]>(rawMoves);
  const explanationsRef = useRef(explanations);
  const inFlightRef = useRef<Set<number>>(new Set());
  const optsRef = useRef({ useLlm, apiKey, userProvider });
  const statusRef = useRef<StreamStatus>("idle");
  const runIdRef = useRef(0);
  const postSeqRef = useRef<number>(0);

  useEffect(() => {
    rawMovesRef.current = rawMoves;
  }, [rawMoves]);

  useEffect(() => {
    explanationsRef.current = explanations;
  }, [explanations]);

  useEffect(() => {
    optsRef.current = { useLlm, apiKey, userProvider };
  }, [useLlm, apiKey, userProvider]);

  useEffect(() => {
    statusRef.current = status;
  }, [status]);

  // Merge LLM explanations on top of engine data. Keeps them safe from stream updates.
  const moves = useMemo(
    () =>
      rawMoves.map((m, i) => {
        const ex = explanations[i];
        if (!ex || !ex.explanation) return m;
        return {
          ...m,
          explanation: ex.explanation,
          lesson: ex.lesson || m.lesson,
          explanation_source: ex.explanation_source || "llm",
        };
      }),
    [rawMoves, explanations]
  );

  const requestExplanation = useCallback(async (index: number): Promise<boolean> => {
    const list = rawMovesRef.current;
    const move = list[index];
    if (!move) return true;
    if (explanationsRef.current[index]) return true;
    if (inFlightRef.current.has(index)) return true;
    const isFinal = !!move.eval_source && move.eval_source !== "local" && (move.eval_source !== "client" || statusRef.current === "done");
    if (!isFinal && statusRef.current !== "done" && pgn) {
      setExplainState((s) => ({ ...s, [index]: "failed" }));
      return false;
    }
    const evidence = moveEvidence(list, index);
    if (!evidence) {
      setExplainState((s) => ({ ...s, [index]: "failed" }));
      return false;
    }

    const runId = runIdRef.current;
    inFlightRef.current.add(index);
    setExplainState((s) => ({ ...s, [index]: "loading" }));
    try {
      const o = optsRef.current;
      const rawRes = await explainEvidenceMove(
        evidence,
        "intermediate",
        o.apiKey,
        o.userProvider
      );
      const res: Explanation = {
        explanation: rawRes.explanation,
        lesson: rawRes.lesson,
        explanation_source: rawRes.explanation_source,
      };
      if (runId !== runIdRef.current) return true;
      if (res && res.explanation) {
        setExplanations((s) => ({
          ...s,
          [index]: {
            explanation: res.explanation,
            lesson: res.lesson,
            explanation_source: res.explanation_source || "llm",
          },
        }));
        setExplainState((s) => ({ ...s, [index]: "done" }));
        return true;
      }
      setExplainState((s) => ({ ...s, [index]: "failed" }));
      return false;
    } catch {
      if (runId === runIdRef.current) setExplainState((s) => ({ ...s, [index]: "failed" }));
      return false;
    } finally {
      inFlightRef.current.delete(index);
    }
  }, []);

  const runServer = async (runId: number, controller: AbortController) => {
    try {
      const res = await analyzeGame(pgn as string, useLlm, apiKey, userProvider);
      if (runId !== runIdRef.current || controller.signal.aborted) return;
      setRawMoves(res.moves.map((move) => normalizeMoveAnalysis(move)));
      setSummary(res.summary);
      setStatus("done");
    } catch (err: unknown) {
      if (runId !== runIdRef.current) return;
      console.error("Server analysis fallback failed:", err);
      setStatus("error");
    }
  };

  const runBrowser = async (runId: number, cancel: { cancelled: boolean }, controller: AbortController) => {
    const engine = new StockfishEngine("lite", 16);
    try {
      const parsed = parsePgn(pgn as string);
      const post = async (evals: PositionEval[]) => {
        const seq = ++postSeqRef.current;
        const res = await analyzeGameWithEvals(pgn as string, evals);
        if (runId !== runIdRef.current || seq < postSeqRef.current) return null;
        setRawMoves(res.moves.map((move) => normalizeMoveAnalysis(move)));
        setSummary(res.summary);
        return res;
      };
      const finalEvals = await scanGame(
        engine, parsed.fens, FAST_PRESET,
        (p) => { if (runId === runIdRef.current) setScan(p); },
        cancel,
        (e1) => { void post(e1).catch(() => undefined); }
      );
      const res = await post(finalEvals);
      if (res && runId === runIdRef.current) {
        setScan(null);
        setStatus("done");
      }
    } catch {
      if (cancel.cancelled || runId !== runIdRef.current) return;
      setScan(null);
      runServer(runId, controller); // fallback: old server-side stream
    } finally {
      engine.terminate();
    }
  };

  // Analyze the game. Runs once per pgn or engineMode.
  useEffect(() => {
    if (!pgn) return;
    const runId = ++runIdRef.current;
    const controller = new AbortController();
    const cancel = { cancelled: false };
    setStatus("streaming");

    if (engineMode === "server") {
      runServer(runId, controller);
    } else {
      void runBrowser(runId, cancel, controller);
    }

    return () => {
      cancel.cancelled = true;
      controller.abort();
      runIdRef.current++;
    };
  }, [pgn, engineMode]);

  return { moves, summary, status, scan, explainState, requestExplanation };
}
