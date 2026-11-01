"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Chess } from "chess.js";
import {
  GameAnalysisResponse,
  GameAnalysisSummary,
  MoveAnalysis,
  analyzeGameWithEvals,
  explainMove,
  streamGame,
} from "@/lib/api";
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
  playerLevel: string;
  useLlm: boolean;
  apiKey?: string;
  userProvider?: string;
  engineMode?: "browser" | "server";
}

const AUTO_EXPLAIN_MAX = 80;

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

export function useGameAnalysis(opts: Options) {
  const { initial, pgn, playerLevel, useLlm, apiKey, userProvider, engineMode = "browser" } = opts;

  const [rawMoves, setRawMoves] = useState<MoveAnalysis[]>(initial.moves);
  const [summary, setSummary] = useState<GameAnalysisSummary>(initial.summary);
  const [status, setStatus] = useState<StreamStatus>("idle");
  const [scan, setScan] = useState<ScanProgress | null>(null);
  const [explanations, setExplanations] = useState<Record<number, Explanation>>({});
  const [explainState, setExplainState] = useState<Record<number, ExplainState>>({});

  const rawMovesRef = useRef<MoveAnalysis[]>(rawMoves);
  rawMovesRef.current = rawMoves;
  const explanationsRef = useRef(explanations);
  explanationsRef.current = explanations;
  const inFlightRef = useRef<Set<number>>(new Set());
  const optsRef = useRef({ playerLevel, useLlm, apiKey, userProvider });
  optsRef.current = { playerLevel, useLlm, apiKey, userProvider };
  const statusRef = useRef<StreamStatus>("idle");
  statusRef.current = status;
  const runIdRef = useRef(0);
  const postSeqRef = useRef<number>(0);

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
    if (!isFinal && statusRef.current !== "done") return true; // not ready yet, not a failure
    const fen = fenBefore(list, index);
    if (!fen) return false;

    const runId = runIdRef.current;
    inFlightRef.current.add(index);
    setExplainState((s) => ({ ...s, [index]: "loading" }));
    try {
      const o = optsRef.current;
      const rawRes = await explainMove(move, fen, o.playerLevel, o.apiKey, o.userProvider);
      const res: Explanation = {
        explanation: rawRes.explanation,
        lesson: rawRes.lesson,
        explanation_source: rawRes.explanation_source,
      };
      if (runId !== runIdRef.current) return true;
      if (res && res.explanation && res.explanation_source === "llm") {
        setExplanations((s) => ({
          ...s,
          [index]: { explanation: res.explanation, lesson: res.lesson, explanation_source: res.explanation_source },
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

  const autoExplain = useCallback(
    async (finalMoves: MoveAnalysis[], runId: number) => {
      if (!optsRef.current.useLlm) return;
      const targets = finalMoves.map((_, i) => i).slice(0, AUTO_EXPLAIN_MAX);
      let fails = 0;
      for (let n = 0; n < targets.length; n++) {
        if (runId !== runIdRef.current) return;
        const i = targets[n];
        if (explanationsRef.current[i]) continue;
        const ok = await requestExplanation(i);
        fails = ok ? 0 : fails + 1;
        if (fails >= 3) {
          const rest = targets.slice(n + 1);
          setExplainState((s) => {
            const next = { ...s };
            for (const j of rest) if (!explanationsRef.current[j]) next[j] = "failed";
            return next;
          });
          return;
        }
      }
    },
    [requestExplanation]
  );

  const runServer = (runId: number, controller: AbortController) => {
    streamGame(
      pgn as string,
      optsRef.current.playerLevel,
      (e) => {
        if (runId !== runIdRef.current) return;
        if (e.type === "move") {
          setRawMoves((prev) => {
            const next = prev.slice();
            next[e.index] = e.move;
            return next;
          });
        } else if (e.type === "done") {
          const finalMoves = e.moves ?? rawMovesRef.current;
          setRawMoves(finalMoves);
          setSummary(e.summary);
          setStatus("done");
          void autoExplain(finalMoves, runId);
        } else if (e.type === "error") {
          setStatus("error");
        }
      },
      controller.signal
    ).catch(() => {
      if (runId === runIdRef.current) setStatus((s) => (s === "done" ? s : "error"));
    });
  };

  const runBrowser = async (runId: number, cancel: { cancelled: boolean }, controller: AbortController) => {
    const engine = new StockfishEngine("lite", 16);
    try {
      const parsed = parsePgn(pgn as string);
      const post = async (evals: PositionEval[]) => {
        const seq = ++postSeqRef.current;
        const res = await analyzeGameWithEvals(pgn as string, optsRef.current.playerLevel, evals);
        if (runId !== runIdRef.current || seq < postSeqRef.current) return null;
        setRawMoves(res.moves);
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
        void autoExplain(res.moves, runId);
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
  }, [pgn, engineMode, autoExplain]);

  useEffect(() => {
    if (pgn || !optsRef.current.useLlm || initial.game_id === "sample-game") return;
    void autoExplain(rawMovesRef.current, runIdRef.current);
  }, []);

  return { moves, summary, status, scan, explainState, requestExplanation };
}
