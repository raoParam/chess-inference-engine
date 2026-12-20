"use client";
import React, { useState } from "react";
import { useAnalysisFocus } from "@/components/NavigationShell";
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
  loaderAnimation: LoaderAnimation;
  onLoaderAnimationChange: (value: LoaderAnimation) => void;
}

export default function SettingsSheet(p: SettingsSheetProps): React.JSX.Element | null {
  const { focused, toggleFocus } = useAnalysisFocus();
  const [tab, setTab] = useState<"general" | "animation">("general");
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
        className="w-full max-w-md max-h-[calc(100dvh-2rem-env(safe-area-inset-top)-env(safe-area-inset-bottom))] overflow-y-auto bg-[#181818] border border-[#363636] rounded-2xl p-4 [padding-bottom:calc(1rem+env(safe-area-inset-bottom))] flex flex-col gap-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-white">Settings</h2>
          <button onClick={p.onClose} aria-label="Close" className="p-1 text-[#a8a6a2] hover:text-white">✕</button>
        </div>
        <div className="grid grid-cols-2 gap-1 rounded-xl border border-[#363430] bg-[#121110] p-1" role="tablist" aria-label="Settings sections">
          {(["general", "animation"] as const).map((key) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={tab === key}
              onClick={() => setTab(key)}
              className={`rounded-lg py-1.5 text-xs font-bold capitalize transition-colors ${
                tab === key ? "bg-[#2b2926] text-white shadow-sm" : "text-[#9e9b94] hover:text-white"
              }`}
            >
              {key}
            </button>
          ))}
        </div>
        {tab === "general" ? (
          <>
            <div className="grid grid-cols-2 gap-2">
              {actions.map(action => (
                <button key={action.label} type="button" disabled={action.disabled}
                  onClick={() => { p.onClose(); action.onClick(); }}
                  className="rounded-lg border border-[#363430] bg-[#262522] px-3 py-2.5 text-sm font-semibold text-[#e0deda] hover:bg-[#363430] disabled:opacity-50">
                  {action.label}
                </button>
              ))}
            </div>
            <div className="border-t border-[#363430]" />
            <label className="flex flex-col gap-2 text-sm text-[#c3c1be]">
              Mobile evaluation bar
              <select value={p.evalPlacement} onChange={event => p.onEvalPlacementChange(event.target.value as EvalPlacement)} className="rounded-lg border border-[#484541] bg-[#262522] p-2 text-white">
                <option value="auto">Automatic</option>
                <option value="top">Above board</option>
                <option value="side">Beside board when space allows</option>
              </select>
            </label>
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
          </>
        ) : (
          <div className="flex flex-col gap-3" role="tabpanel" aria-label="Animation settings">
            <span className="text-xs font-semibold text-[#a8a6a2]">Move classification animation</span>
            <div className="flex flex-col gap-2">
              {[
                {
                  id: "flipping" as const,
                  title: "Flipping move classes",
                  desc: "Smoothly cycles through move classifications while Stockfish evaluates",
                },
                {
                  id: "simple" as const,
                  title: "Simple loader",
                  desc: "Classic spinning ring indicator on the target square",
                },
              ].map((option) => {
                const selected = p.loaderAnimation === option.id;
                return (
                  <button
                    key={option.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => p.onLoaderAnimationChange(option.id)}
                    className={`text-left rounded-xl border p-3 transition-colors ${
                      selected
                        ? "border-[#81b64c] bg-[#263321]"
                        : "border-[#363430] bg-[#1b1a17] hover:border-[#555]"
                    }`}
                  >
                    <div className="text-sm font-bold text-white">{option.title}</div>
                    <div className="text-xs text-[#a8a6a2] mt-0.5">{option.desc}</div>
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
