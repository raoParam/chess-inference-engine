"use client";
import React, { useEffect } from "react";
import { useAnalysisFocus } from "@/components/NavigationShell";
import CoachVoiceSettings from "@/components/CoachVoiceSettings";
import type { EvalPlacement, LoaderAnimation } from "@/lib/hooks/useEngineSettings";

interface AnalysisAction {
  label: string;
  onClick: () => void;
  disabled?: boolean;
}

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
  onFlipBoard: () => void;
  actions?: AnalysisAction[];
  evalPlacement: EvalPlacement;
  onEvalPlacementChange: (value: EvalPlacement) => void;
  loaderAnimation?: LoaderAnimation;
  onLoaderAnimationChange?: (value: LoaderAnimation) => void;
}

export default function SettingsSheet(p: SettingsSheetProps): React.JSX.Element | null {
  const { focused, toggleFocus } = useAnalysisFocus();
  useEffect(() => {
    if (!p.open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") p.onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [p.open, p.onClose]);
  if (!p.open) return null;
  const actions: AnalysisAction[] = [
    { label: "Flip board", onClick: p.onFlipBoard },
    { label: focused ? "Exit full screen" : "Full screen", onClick: toggleFocus },
    ...(p.actions || []),
  ];
  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-black/70 p-4 [padding-top:calc(1rem+env(safe-area-inset-top))] [padding-bottom:calc(1rem+env(safe-area-inset-bottom))]" onClick={p.onClose}>
      <div
        role="dialog" aria-modal="true" aria-label="Analysis settings"
        className="w-full max-w-md max-h-[calc(100dvh-2rem-env(safe-area-inset-top)-env(safe-area-inset-bottom))] overflow-y-auto bg-[#181818] border border-[#363636] rounded-2xl p-4 flex flex-col gap-3.5"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-white">Settings</h2>
          <button
            type="button"
            onClick={p.onClose}
            aria-label="Close"
            className="size-11 -mr-2 flex items-center justify-center rounded-xl text-[#a8a6a2] hover:text-white hover:bg-[#262522] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
          >
            ✕
          </button>
        </div>
        <div className="grid grid-cols-2 gap-2">
          {actions.map(action => (
            <button key={action.label} type="button" disabled={action.disabled}
              onClick={() => { p.onClose(); action.onClick(); }}
              className="min-h-[44px] rounded-lg border border-[#363430] bg-[#262522] px-3 py-2.5 text-sm font-semibold text-[#e0deda] hover:bg-[#363430] disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]">
              {action.label}
            </button>
          ))}
        </div>
        <div className="border-t border-[#363430]" />
        <label className="flex flex-col gap-2 text-sm text-[#c3c1be]">
          Mobile evaluation bar
          <select value={p.evalPlacement} onChange={event => p.onEvalPlacementChange(event.target.value as EvalPlacement)} className="min-h-[44px] rounded-lg border border-[#484541] bg-[#262522] px-3 py-2 text-white [color-scheme:dark] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]">
            <option value="auto">Automatic</option>
            <option value="top">Above board</option>
            <option value="side">Beside board when space allows</option>
          </select>
        </label>
        <div className="flex flex-col">
          <label className="min-h-[44px] flex items-center gap-2.5 text-sm text-[#c3c1be] cursor-pointer">
            <input type="checkbox" checked={p.useLlm} onChange={(e) => p.onToggleLlm(e.target.checked)} className="size-4 accent-[#81b64c]" />
            AI explanations
          </label>
          <label className="min-h-[44px] flex items-center gap-2.5 text-sm text-[#c3c1be] cursor-pointer">
            <input
              type="checkbox"
              checked={p.analysisOn}
              onChange={(e) => p.onAnalysisOnChange(e.target.checked)}
              className="size-4 accent-[#81b64c]"
            />
            Live analysis lines
          </label>
        </div>
        <div className="flex flex-col gap-2">
          <span className="text-xs font-semibold text-[#a8a6a2]">Engine lines</span>
          <div className="flex gap-1.5">
            {[1, 2, 3].map((n) => (
              <button
                key={n}
                type="button"
                aria-pressed={p.multipv === n}
                onClick={() => p.onMultipvChange(n)}
                className={`flex-1 min-h-[40px] px-2 py-1.5 rounded-lg text-xs font-bold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                  p.multipv === n ? "bg-[#81b64c] text-[#1d2817]" : "bg-[#1b1a17] text-[#a8a6a2] border border-[#363430] hover:text-white"
                }`}
              >
                {n}
              </button>
            ))}
          </div>
        </div>
        <div className="flex flex-col gap-2">
          <span className="text-xs font-semibold text-[#a8a6a2]">Analysis time per position</span>
          <div className="flex gap-1.5">
            {[
              { label: "1s", ms: 1000 },
              { label: "3s", ms: 3000 },
              { label: "5s", ms: 5000 },
              { label: "10s", ms: 10000 },
            ].map((opt) => (
              <button
                key={opt.ms}
                type="button"
                aria-pressed={p.movetimeMs === opt.ms}
                onClick={() => p.onMovetimeChange(opt.ms)}
                className={`flex-1 min-h-[40px] px-2 py-1.5 rounded-lg text-xs font-bold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                  p.movetimeMs === opt.ms ? "bg-[#81b64c] text-[#1d2817]" : "bg-[#1b1a17] text-[#a8a6a2] border border-[#363430] hover:text-white"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
        <div className="border-t border-[#363430]" />
        <CoachVoiceSettings />
      </div>
    </div>
  );
}
