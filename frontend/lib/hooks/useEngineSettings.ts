"use client";

import { useState, useEffect, useCallback } from "react";

const STORAGE_KEY = "mw_engine_settings";
const VALID_MOVETIMES = [1000, 3000, 5000, 10000];
export type EvalPlacement = "auto" | "top" | "side";
export type LoaderAnimation = "flipping" | "simple";

export function useEngineSettings(initialLlm = true, forceInitialAnalysis = false) {
  const [multipv, setMultipvState] = useState<number>(3);
  const [movetimeMs, setMovetimeMsState] = useState<number>(3000);
  const [analysisOn, setAnalysisOnState] = useState<boolean>(true);
  const [showSettings, setShowSettings] = useState<boolean>(false);
  const [useLlm, setUseLlm] = useState<boolean>(initialLlm);
  const [evalPlacement, setEvalPlacementState] = useState<EvalPlacement>("auto");
  const [loaderAnimation, setLoaderAnimationState] = useState<LoaderAnimation>("flipping");

  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        const parsedMpv = Math.min(3, Math.max(1, Number(parsed.multipv) || 3));
        setMultipvState(parsedMpv);
        const parsedMs = VALID_MOVETIMES.includes(Number(parsed.movetimeMs))
          ? Number(parsed.movetimeMs)
          : 3000;
        setMovetimeMsState(parsedMs);
        if (parsed.evalPlacement === "top" || parsed.evalPlacement === "side") {
          setEvalPlacementState(parsed.evalPlacement);
        }
        if (!forceInitialAnalysis && typeof parsed.analysisOn === "boolean") {
          setAnalysisOnState(parsed.analysisOn);
        }
        if (parsed.loaderAnimation === "flipping" || parsed.loaderAnimation === "simple") {
          setLoaderAnimationState(parsed.loaderAnimation);
        }
      }
    } catch {}
  }, [forceInitialAnalysis]);

  const setMultipv = useCallback((n: number) => {
    setMultipvState(n);
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...saved, multipv: n }));
    } catch {}
  }, []);

  const setMovetimeMs = useCallback((ms: number) => {
    setMovetimeMsState(ms);
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...saved, movetimeMs: ms }));
    } catch {}
  }, []);

  const setAnalysisOn = useCallback((v: boolean) => {
    setAnalysisOnState(v);
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...saved, analysisOn: v }));
    } catch {}
  }, []);

  const setEvalPlacement = useCallback((value: EvalPlacement) => {
    setEvalPlacementState(value);
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...saved, evalPlacement: value }));
    } catch {}
  }, []);

  const setLoaderAnimation = useCallback((value: LoaderAnimation) => {
    setLoaderAnimationState(value);
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...saved, loaderAnimation: value }));
    } catch {}
  }, []);

  return {
    multipv,
    setMultipv,
    movetimeMs,
    setMovetimeMs,
    analysisOn,
    setAnalysisOn,
    showSettings,
    setShowSettings,
    useLlm,
    setUseLlm,
    evalPlacement,
    setEvalPlacement,
    loaderAnimation,
    setLoaderAnimation,
  };
}
