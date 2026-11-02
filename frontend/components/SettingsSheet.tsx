"use client";
import React from "react";

interface SettingsSheetProps {
  open: boolean;
  onClose: () => void;
  playerLevel: string;
  onPlayerLevelChange: (l: string) => void;
  useLlm: boolean;
  onToggleLlm: (v: boolean) => void;
  apiKey: string;
  onApiKeyChange: (k: string) => void;
  multipv: number;
  onMultipvChange: (n: number) => void;
  movetimeMs: number;
  onMovetimeChange: (ms: number) => void;
}

export default function SettingsSheet(p: SettingsSheetProps): React.JSX.Element | null {
  if (!p.open) return null;
  return (
    <div className="fixed inset-0 z-40 flex items-end lg:items-center justify-center bg-black/60" onClick={p.onClose}>
      <div
        className="w-full max-w-md bg-[#262522] border border-[#363430] rounded-t-2xl lg:rounded-2xl p-4 flex flex-col gap-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-white">Settings</h2>
          <button onClick={p.onClose} aria-label="Close" className="p-1 text-[#a8a6a2] hover:text-white">✕</button>
        </div>
        <div className="flex flex-col gap-2">
          <span className="text-xs font-semibold text-[#a8a6a2]">Coaching level</span>
          <div className="flex gap-1">
            {["beginner", "intermediate", "advanced"].map((lvl) => (
              <button
                key={lvl}
                onClick={() => p.onPlayerLevelChange(lvl)}
                className={`flex-1 px-2 py-1.5 rounded-lg capitalize text-xs font-bold transition ${
                  p.playerLevel === lvl ? "bg-[#81b64c] text-white" : "bg-[#1b1a17] text-[#a8a6a2] border border-[#363430]"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>
        </div>
        <label className="flex items-center gap-2 text-sm text-[#c3c1be]">
          <input type="checkbox" checked={p.useLlm} onChange={(e) => p.onToggleLlm(e.target.checked)} className="accent-[#81b64c]" />
          AI explanations
        </label>
        {p.useLlm && (
          <input
            type="password"
            placeholder="Your API key (optional)"
            value={p.apiKey}
            onChange={(e) => p.onApiKeyChange(e.target.value)}
            className="bg-[#1b1a17] border border-[#363430] text-white px-3 py-2 rounded-lg text-xs focus:outline-none focus:border-[#81b64c]"
          />
        )}
        <div className="flex flex-col gap-2">
          <span className="text-xs font-semibold text-[#a8a6a2]">Engine lines</span>
          <div className="flex gap-1">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                key={n}
                onClick={() => p.onMultipvChange(n)}
                className={`flex-1 px-2 py-1.5 rounded-lg text-xs font-bold transition ${
                  p.multipv === n ? "bg-[#81b64c] text-white" : "bg-[#1b1a17] text-[#a8a6a2] border border-[#363430]"
                }`}
              >
                {n}
              </button>
            ))}
          </div>
        </div>
        <div className="flex flex-col gap-2">
          <span className="text-xs font-semibold text-[#a8a6a2]">Analysis time per position</span>
          <div className="flex gap-1">
            {[
              { label: "1s", ms: 1000 },
              { label: "3s", ms: 3000 },
              { label: "8s", ms: 8000 },
              { label: "15s", ms: 15000 },
            ].map((opt) => (
              <button
                key={opt.ms}
                onClick={() => p.onMovetimeChange(opt.ms)}
                className={`flex-1 px-2 py-1.5 rounded-lg text-xs font-bold transition ${
                  p.movetimeMs === opt.ms ? "bg-[#81b64c] text-white" : "bg-[#1b1a17] text-[#a8a6a2] border border-[#363430]"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
