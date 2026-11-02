"use client";
import { useEffect, useRef, useState } from "react";
import { EngineLine, StockfishEngine } from "@/lib/engine/stockfishEngine";

export function useLiveAnalysis(fen: string | null, opts: { enabled: boolean; multipv: number; movetimeMs: number }) {
  const [lines, setLines] = useState<EngineLine[]>([]);
  const [depth, setDepth] = useState(0);
  const engineRef = useRef<StockfishEngine | null>(null);
  const tokenRef = useRef(0);

  useEffect(() => {
    return () => {
      tokenRef.current++;
      engineRef.current?.terminate();
      engineRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!fen || !opts.enabled) {
      tokenRef.current++;
      engineRef.current?.stop();
      setLines([]);
      setDepth(0);
      return;
    }
    if (!engineRef.current) engineRef.current = new StockfishEngine("lite", 16);
    const engine = engineRef.current;
    const token = ++tokenRef.current;
    engine.stop();
    setLines([]);
    setDepth(0);
    engine
      .analyze(fen, {
        movetimeMs: opts.movetimeMs,
        multipv: opts.multipv,
        isStale: () => token !== tokenRef.current,
        onUpdate: (ls, d) => {
          if (token === tokenRef.current) {
            setLines(ls);
            setDepth(d);
          }
        },
      })
      .catch(() => undefined);
  }, [fen, opts.enabled, opts.multipv, opts.movetimeMs]);

  return { lines, depth };
}
