"use client";

import { useEffect, useRef, useState } from "react";
import { Chess } from "chess.js";
import { EngineLine, StockfishEngine } from "@/lib/engine/stockfishEngine";

export interface PositionAnalysisSnapshot {
  revision: number;
  fen: string;
  turn: "w" | "b";
  multipv: number;
  movetimeMs: number;
}

export interface LiveAnalysisResult {
  lines: EngineLine[];
  depth: number;
  snapshot: PositionAnalysisSnapshot | null;
  searching: boolean;
}

export function areEngineLinesEqual(prev: EngineLine[], next: EngineLine[]): boolean {
  if (prev === next) return true;
  if (!prev || !next || prev.length !== next.length) return false;
  for (let i = 0; i < prev.length; i++) {
    const a = prev[i];
    const b = next[i];
    if (
      a.multipv !== b.multipv ||
      a.depth !== b.depth ||
      a.cp !== b.cp ||
      a.mate !== b.mate ||
      a.pv.length !== b.pv.length
    ) return false;
    for (let j = 0; j < a.pv.length; j++) {
      if (a.pv[j] !== b.pv[j]) return false;
    }
  }
  return true;
}

export function useLiveAnalysis(
  input: string | PositionAnalysisSnapshot | null,
  opts?: { enabled: boolean; multipv: number; movetimeMs: number }
) {
  const snapshot = typeof input === "string" || input === null
    ? null
    : input;
  const fen = typeof input === "string" ? input : snapshot?.fen ?? null;
  const enabled = snapshot ? true : (opts?.enabled ?? true);
  const multipv = snapshot?.multipv ?? opts?.multipv ?? 1;
  const movetimeMs = snapshot?.movetimeMs ?? opts?.movetimeMs ?? 1000;
  const revision = snapshot?.revision ?? 0;

  const [result, setResult] = useState<LiveAnalysisResult>({
    lines: [],
    depth: 0,
    snapshot: null,
    searching: false,
  });
  const engineRef = useRef<StockfishEngine | null>(null);
  const latestRequestRef = useRef(0);

  useEffect(() => {
    return () => {
      latestRequestRef.current++;
      engineRef.current?.terminate();
      engineRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!fen || !enabled) {
      latestRequestRef.current++;
      engineRef.current?.stop();
      setResult({ lines: [], depth: 0, snapshot: null, searching: false });
      return;
    }

    let turn: "w" | "b";
    try {
      turn = new Chess(fen).turn();
    } catch {
      latestRequestRef.current++;
      setResult({ lines: [], depth: 0, snapshot: null, searching: false });
      return;
    }

    const currentSnapshot: PositionAnalysisSnapshot = {
      revision,
      fen,
      turn,
      multipv,
      movetimeMs,
    };
    const requestId = ++latestRequestRef.current;
    engineRef.current?.stop();
    setResult({ lines: [], depth: 0, snapshot: null, searching: true });

    if (!engineRef.current) engineRef.current = new StockfishEngine("lite", 16);
    const engine = engineRef.current;
    engine
      .analyze(fen, {
        movetimeMs,
        multipv,
        isStale: () => latestRequestRef.current !== requestId,
        onUpdate: (lines, depth) => {
          if (latestRequestRef.current !== requestId) return;
          const ordered = [...lines].sort((a, b) => a.multipv - b.multipv);
          setResult({ lines: ordered, depth, snapshot: currentSnapshot, searching: true });
        },
      })
      .then((evaluation) => {
        if (latestRequestRef.current !== requestId) return;
        if (!evaluation.lines.length) return;
        const ordered = [...evaluation.lines].sort((a, b) => a.multipv - b.multipv);
        setResult({
          lines: ordered,
          depth: evaluation.depth,
          snapshot: currentSnapshot,
          searching: false,
        });
      })
      .catch(() => {
        if (latestRequestRef.current !== requestId) return;
        setResult({ lines: [], depth: 0, snapshot: null, searching: false });
      });
  }, [fen, enabled, multipv, movetimeMs, revision]);

  const identityMatches =
    enabled &&
    fen !== null &&
    result.snapshot !== null &&
    result.snapshot.revision === revision &&
    result.snapshot.fen === fen &&
    result.snapshot.multipv === multipv &&
    result.snapshot.movetimeMs === movetimeMs;

  return {
    lines: identityMatches ? result.lines : [],
    depth: identityMatches ? result.depth : 0,
    searching: identityMatches ? result.searching : Boolean(fen && enabled),
    snapshot: identityMatches ? result.snapshot : null,
  };
}
