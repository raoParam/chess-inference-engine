"use client";
import React from "react";
import AppearanceSettings from "@/components/AppearanceSettings";

interface SettingsSheetProps {
  open: boolean;
  onClose: () => void;
  useLlm: boolean;
  onToggleLlm: (v: boolean) => void;
  multipv: number;
  onMultipvChange: (n: number) => void;
  movetimeMs: number;
  onMovetimeChange: (ms: number) => void;
  analysisOn: boolean;
  onAnalysisOnChange: (v: boolean) => void;
}

export default function SettingsSheet(p: SettingsSheetProps): React.JSX.Element | null {
  if (!p.open) return null;
  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-black/70 p-4 [padding-top:calc(1rem+env(safe-area-inset-top))] [padding-bottom:calc(1rem+env(safe-area-inset-bottom))]" onClick={p.onClose}>
      <div
        role="dialog" aria-modal="true" aria-label="Analysis settings"
        className="w-full max-w-md max-h-[calc(100dvh-2rem-env(safe-area-inset-top)-env(safe-area-inset-bottom))] overflow-y-auto bg-[#181818] border border-[#363636] rounded-2xl p-4 [padding-bottom:calc(1rem+env(safe-area-inset-bottom))] flex flex-col gap-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-white">Settings</h2>
          <button onClick={p.onClose} aria-label="Close" className="p-1 text-[#a8a6a2] hover:text-white">✕</button>
        </div>
        <AppearanceSettings />
        <div className="border-t border-[#343434]" />
        <label className="flex items-center gap-2 text-sm text-[#c3c1be]">
          <input type="checkbox" checked={p.useLlm} onChange={(e) => p.onToggleLlm(e.target.checked)} className="accent-[#81b64c]" />
          AI explanations
        </label>
        <label className="flex items-center gap-2 text-sm text-[#c3c1be]">
          <input
            type="checkbox"
            checked={p.analysisOn}
            onChange={(e) => p.onAnalysisOnChange(e.target.checked)}
            className="accent-[#81b64c]"
          />
          Live analysis lines
        </label>
        <div className="flex flex-col gap-2">
          <span className="text-xs font-semibold text-[#a8a6a2]">Engine lines</span>
          <div className="flex gap-1">
            {[1, 2, 3].map((n) => (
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
              { label: "5s", ms: 5000 },
              { label: "10s", ms: 10000 },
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
