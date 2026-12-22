"use client";
import React, { useMemo } from "react";
import { Chess } from "chess.js";
import { EngineLine } from "@/lib/engine/stockfishEngine";
import { formatEval, uciLineToSan } from "@/lib/engine/format";

interface Props {
  fen: string;
  lines: EngineLine[];
  depth: number;
  multipv: number;
  enabled: boolean;
  waiting: boolean;
}

const HIDE_SCROLL = "[scrollbar-width:none] [&::-webkit-scrollbar]:hidden";

export default function AnalysisLines(p: Props): React.JSX.Element {
  const terminalStatus = useMemo(() => {
    try {
      const board = new Chess(p.fen);
      if (board.isCheckmate()) return "Checkmate";
      if (board.isStalemate()) return "Stalemate";
      if (board.isDraw()) return "Draw";
    } catch {}
    return null;
  }, [p.fen]);
  const rows = useMemo(
    () => p.lines.map((l) => ({
      key: l.multipv,
      ev: formatEval(l),
      san: l.sans?.length ? l.sans.join(" ") : uciLineToSan(p.fen, l.pv, 10),
    })),
    [p.lines, p.fen]
  );
  return (
    <div className={`max-h-[22dvh] bg-[#262522] border border-[#363430] rounded-xl p-1.5 flex flex-col gap-1 overflow-y-auto ${HIDE_SCROLL}`}>
      {terminalStatus ? (
        <p className="m-auto text-xs text-[#e0deda]">{terminalStatus}</p>
      ) : !p.enabled ? (
        <p className="m-auto text-[11px] text-[#a8a6a2]">Live analysis is off (see Settings)</p>
      ) : p.waiting ? (
        <p className="m-auto text-[11px] text-[#a8a6a2]">Analysis starts after the game scan</p>
      ) : rows.length === 0 ? (
        <div role="status" aria-label="Loading engine lines" className="flex flex-col gap-1">
          {Array.from({ length: p.multipv }).map((_, i) => <div key={i} className="h-[clamp(22px,3.2dvh,30px)] shrink-0 rounded bg-[#1b1a17] motion-safe:animate-pulse" />)}
        </div>
      ) : (
        rows.map((r, i) => (
          <div key={r.key} className="flex items-center gap-2 h-[clamp(22px,3.2dvh,30px)] shrink-0">
            <span className="min-w-12 shrink-0 text-center font-mono text-[length:clamp(11px,1.5dvh,13px)] font-bold tabular-nums text-white bg-[#1b1a17] rounded px-1.5">{r.ev}</span>
            <span className={`flex-1 min-w-0 font-mono text-[length:clamp(11px,1.5dvh,14px)] text-[#e0deda] whitespace-nowrap overflow-x-auto [mask-image:linear-gradient(to_right,black_calc(100%-16px),transparent)] pr-3 ${HIDE_SCROLL}`}>{r.san}</span>
            {i === 0 && p.depth > 0 && <span className="shrink-0 text-[10px] text-[#a8a6a2] font-mono tabular-nums">d{p.depth}</span>}
          </div>
        ))
      )}
    </div>
  );
}
