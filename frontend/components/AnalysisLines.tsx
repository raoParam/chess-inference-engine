"use client";
import React, { useMemo } from "react";
import { EngineLine } from "@/lib/engine/stockfishEngine";
import { formatEval, uciLineToSan } from "@/lib/engine/format";

interface Props {
  fen: string;
  lines: EngineLine[];
  depth: number;
  multipv: number;
  enabled: boolean;
  waiting: boolean;
  engineLabel: string;
  onToggle: (v: boolean) => void;
  onOpenSettings: () => void;
}

export default function AnalysisLines(p: Props): React.JSX.Element {
  const rows = useMemo(
    () => p.lines.map((l) => ({ key: l.multipv, ev: formatEval(l), san: uciLineToSan(p.fen, l.pv, 10) })),
    [p.lines, p.fen]
  );
  return (
    <div className="bg-[#262522] border border-[#363430] rounded-2xl p-2.5 flex flex-col gap-2">
      <div className="flex items-center gap-2">
        <button
          role="switch"
          aria-checked={p.enabled}
          onClick={() => p.onToggle(!p.enabled)}
          className={`relative w-10 h-6 shrink-0 rounded-full transition ${p.enabled ? "bg-[#81b64c]" : "bg-[#3d3a36]"}`}
        >
          <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white transition-all ${p.enabled ? "left-[1.15rem]" : "left-0.5"}`} />
        </button>
        <span className="text-sm font-bold text-white mr-auto">Analysis</span>
        <span className="text-[11px] text-[#a8a6a2] font-mono">
          {p.enabled && p.depth > 0 ? `depth=${p.depth} | ` : ""}
          {p.engineLabel}
        </span>
        <button onClick={p.onOpenSettings} aria-label="Engine settings" className="p-1 text-[#a8a6a2] hover:text-white">⚙️</button>
      </div>
      {p.enabled && p.waiting && (
        <p className="text-xs text-[#a8a6a2] px-1 py-2">Analysis starts after the game scan finishes.</p>
      )}
      {p.enabled && !p.waiting && (
        <div className="flex flex-col gap-1.5">
          {rows.length === 0
            ? Array.from({ length: p.multipv }).map((_, i) => (
                <div key={i} className="h-9 rounded-lg bg-[#1b1a17] animate-pulse" />
              ))
            : rows.map((r) => (
                <div key={r.key} className="flex items-center gap-2 h-9 px-2 rounded-lg bg-[#1b1a17]">
                  <span className="w-12 shrink-0 text-center font-mono text-xs font-bold text-white bg-[#262522] rounded px-1 py-0.5">{r.ev}</span>
                  <span className="font-mono text-[13px] text-[#e0deda] whitespace-nowrap overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">{r.san}</span>
                </div>
              ))}
        </div>
      )}
    </div>
  );
}
