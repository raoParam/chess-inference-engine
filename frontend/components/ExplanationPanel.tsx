"use client";

import React, { useEffect, useRef, useState } from "react";
import { MoveAnalysis } from "../lib/api";
import { formatPawns, toFigurine } from "@/lib/engine/format";
import { CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";
import {
  buildCoachSpeechText,
  isSpeechSupported,
  speakCoachText,
  stopCoachSpeech,
} from "@/lib/coachVoice";

interface ExplanationPanelProps {
  analysis: MoveAnalysis | null;
  onExplain?: () => void;
  onDebug?: () => Promise<unknown>;
  explainState?: "not_requested" | "loading" | "completed" | "error" | "done" | "failed";
  aiWaiting?: boolean;
  emptyText?: string;
  fen?: string;
  liveMate?: number | null;
  errorMessage?: string;
}

function ScrollExplanation({ analysis }: { analysis: MoveAnalysis }) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);
  const uncertain = (typeof analysis.confidence === "number" && analysis.confidence < 0.7) ||
    analysis.story_type === "UNEXPLAINED";
  useEffect(() => {
    const box = scrollRef.current;
    if (!box) return;
    box.scrollTop = 0;
    const update = () => setMore(box.scrollHeight - box.scrollTop - box.clientHeight > 2);
    const observer = new ResizeObserver(update);
    observer.observe(box);
    update();
    box.addEventListener("scroll", update, { passive: true });
    return () => { observer.disconnect(); box.removeEventListener("scroll", update); };
  }, [analysis.explanation, analysis.move_uci, analysis.headline, analysis.lesson, analysis.line, uncertain]);
  return (
    <div className="coach-scroll-wrap">
      <div className="coach-scroll" ref={scrollRef} role="region" tabIndex={0} aria-label="Move explanation">
        {analysis.headline && !analysis.explanation.toLowerCase().includes(analysis.headline.toLowerCase()) &&
          <p className="font-semibold text-[#e0deda] mb-1">{analysis.headline}</p>}
        <p>{analysis.explanation}</p>
        {analysis.line && (
          <p className="mt-1.5 font-medium text-[#dbd9d2] break-words" aria-label={"Continuation: " + analysis.line}>
            {toFigurine(analysis.line)}
          </p>
        )}
        {analysis.lesson && <p className="mt-1.5"><span className="font-semibold">Lesson</span>{" "}{analysis.lesson}</p>}
        {uncertain && <p className="mt-1.5 text-[11px] text-[#a8a6a2]">Not fully sure about this one</p>}
      </div>
      {more && <span className="coach-scroll-more" aria-hidden="true" />}
    </div>
  );
}

export default function ExplanationPanel({
  analysis,
  onExplain,
  onDebug,
  explainState,
  aiWaiting = false,
  emptyText = "Select a move",
  fen,
  liveMate,
  errorMessage,
}: ExplanationPanelProps): React.JSX.Element {
  const [debugEnabled, setDebugEnabled] = useState(false);
  const [debugStatus, setDebugStatus] = useState("Copy debug");
  const [speaking, setSpeaking] = useState(false);
  const [speechSupported, setSpeechSupported] = useState(false);
  useEffect(() => {
    setSpeechSupported(isSpeechSupported());
    return () => {
      stopCoachSpeech();
    };
  }, []);
  useEffect(() => {
    stopCoachSpeech();
    setSpeaking(false);
  }, [analysis?.move_uci, analysis?.explanation, fen]);
  const toggleSpeak = () => {
    if (!analysis) return;
    if (speaking) {
      stopCoachSpeech();
      setSpeaking(false);
      return;
    }
    const text = buildCoachSpeechText({
      headline: analysis.headline,
      explanation: analysis.explanation,
      lesson: analysis.lesson,
    });
    if (!text) return;
    setSpeaking(true);
    speakCoachText(text, {
      onEnd: () => setSpeaking(false),
    });
  };
  useEffect(() => {
    const sync = () => setDebugEnabled(localStorage.getItem("mw_debug") === "1");
    sync();
    window.addEventListener("storage", sync);
    window.addEventListener("focus", sync);
    return () => { window.removeEventListener("storage", sync); window.removeEventListener("focus", sync); };
  }, []);
  useEffect(() => setDebugStatus("Copy debug"), [analysis?.move_uci, fen]);
  const copyDebug = async () => {
    if (!onDebug) return;
    setDebugStatus("Copying…");
    try {
      const debug = await onDebug();
      if (!debug) throw new Error("Debug unavailable");
      await navigator.clipboard.writeText(JSON.stringify(debug, null, 2));
      setDebugStatus("Copied");
    } catch { setDebugStatus("Retry debug"); }
  };
  if (!analysis) {
    return (
      <div className="h-full w-full flex items-center gap-2.5">
        <div className="flex-1 min-w-0 h-full bg-[#262522] border border-[#363430] rounded-xl p-2.5 flex items-center justify-center text-center text-[#a8a6a2] text-xs">
          {emptyText}
        </div>
        <div className="shrink-0 w-[clamp(76px,21vw,96px)] flex flex-col items-center justify-center opacity-60">
          <img
            src="/coach.webp"
            alt="Coach"
            width={96}
            height={96}
            className="w-full aspect-square object-cover rounded-2xl"
          />
        </div>
      </div>
    );
  }

  const cls = analysis.classification ? analysis.classification.toUpperCase() : "GOOD";
  const badge = CLASSIFICATION_CONFIG[cls];
  const isLoading = aiWaiting || explainState === "loading";
  const isFailed = explainState === "error" || explainState === "failed";
  const hasExplanation = Boolean(analysis.explanation);
  const isDone = hasExplanation && (explainState === "completed" || explainState === "done" ||
    analysis.explanationState === "completed" || Boolean(analysis.story_type));

  return (
    <div className="h-full w-full flex items-center gap-2.5">
      {/* Explanation Box (Card) */}
      <div className="flex-1 min-w-0 h-full bg-[#262522] border border-[#363430] rounded-xl p-2.5 flex flex-col overflow-hidden text-[#e0deda]">
        {isLoading ? (
          // 1. While analyzing / waiting for response: Spinner inside explanation box
          <div role="status" aria-live="polite" className="h-full flex flex-col items-center justify-center gap-2 animate-in fade-in duration-150">
            <span className="h-7 w-7 rounded-full border-[2.5px] border-[#81b64c] border-t-transparent animate-spin shrink-0" aria-hidden="true" />
            <span className="text-[11px] font-semibold text-[#a8a6a2] tracking-wide motion-safe:animate-pulse">
              Coach is analyzing...
            </span>
          </div>
        ) : isDone && hasExplanation && !isFailed ? (
          // 2. When explanation has arrived: Header at top, explanation scrollable below
          <div className="flex flex-col h-full animate-in fade-in duration-200">
            <div className="flex items-center justify-between gap-1.5 shrink-0 pb-1 border-b border-[#363430]/40">
              <div className="flex items-center gap-1.5 min-w-0">
                {badge && <span className={`size-6 rounded-full flex items-center justify-center text-sm leading-none shrink-0 ${badge.bg}`}>{badge.icon}</span>}
                <span className={`text-[length:clamp(12px,1.7dvh,14px)] font-bold truncate ${CLASSIFICATION_CONFIG[cls]?.titleColor ?? "text-white"}`}>
                  {analysis.move_san} {CLASSIFICATION_CONFIG[cls]?.title ?? ""}
                </span>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                {speechSupported && (
                  <button
                    type="button"
                    onClick={toggleSpeak}
                    aria-label={speaking ? "Stop reading explanation" : "Read explanation aloud"}
                    aria-pressed={speaking}
                    title={speaking ? "Stop" : "Listen to coach"}
                    className={`size-6 rounded-md grid place-items-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                      speaking
                        ? "bg-[#81b64c] text-[#1d2817]"
                        : "bg-[#1b1a17] border border-[#363430] text-[#c3c1be] hover:text-white hover:border-[#81b64c]"
                    }`}
                  >
                    {speaking ? (
                      <svg className="size-3.5" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                        <rect x="6" y="6" width="12" height="12" rx="2" />
                      </svg>
                    ) : (
                      <svg className="size-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
                        <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
                        <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
                      </svg>
                    )}
                  </button>
                )}
                <span className="font-mono text-[11px] bg-[#1b1a17] border border-[#363430] rounded px-1.5 py-0.5 text-white shrink-0 tabular-nums">
                  {formatPawns(analysis.eval_after, fen, liveMate, analysis.continuation)}
                </span>
              </div>
            </div>

            <ScrollExplanation analysis={analysis} />
          </div>
        ) : isFailed ? (
          // 3. When explanation failed to generate
          <div role="alert" className="h-full flex flex-col items-center justify-center text-center gap-1 px-2 animate-in fade-in duration-150">
            <span className="text-xs text-[#fa412d] font-semibold">Could not generate coaching explanation</span>
            <span className="text-[11px] text-[#a8a6a2]">
              {errorMessage || "Click Retry to try again"}
            </span>
          </div>
        ) : (
          // 4. Initial state before clicking explain: Move summary in center of box
          <div className="h-full flex flex-col items-center justify-center text-center gap-1.5 px-2 animate-in fade-in duration-150">
            <div className="flex items-center justify-center gap-1.5 flex-wrap">
              {badge && <span className={`size-6 rounded-full flex items-center justify-center text-sm leading-none shrink-0 ${badge.bg}`}>{badge.icon}</span>}
              <span className={`text-[length:clamp(14px,2dvh,16px)] font-bold ${CLASSIFICATION_CONFIG[cls]?.titleColor ?? "text-white"}`}>
                {analysis.move_san || "Move"} {CLASSIFICATION_CONFIG[cls]?.title ?? ""}
              </span>
              <span className="font-mono text-[11px] bg-[#1b1a17] border border-[#363430] rounded px-1.5 py-0.5 text-white/90 tabular-nums">
                {formatPawns(analysis.eval_after, fen, liveMate, analysis.continuation)}
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Outside Explanation Box: Coach Image & Attached Explain Button */}
      <div className="shrink-0 w-[clamp(76px,21vw,96px)] flex flex-col items-center justify-center">
        <img
          src="/coach.webp"
          alt="Coach"
          width={96}
          height={96}
          className="w-full aspect-square object-cover rounded-2xl shadow-md"
        />
        {isLoading ? (
          // Independent per-move explanation loading state
          <button
            type="button"
            disabled
            className="min-h-[28px] text-[#a8a6a2] text-[11px] font-semibold tracking-wide px-2 py-1 cursor-not-allowed select-none flex items-center gap-1"
            title="Explanation in progress"
          >
            <span className="h-2.5 w-2.5 shrink-0 rounded-full border border-[#81b64c] border-t-transparent animate-spin" aria-hidden="true" />
            <span>Explaining…</span>
          </button>
        ) : isDone ? (
          <button
            type="button"
            disabled
            className="min-h-[28px] text-[#81b64c] text-[12px] font-bold tracking-wide px-2 py-1 cursor-default"
            title="Explanation completed"
          >
            Explained
          </button>
        ) : isFailed && onExplain ? (
          <button
            type="button"
            onClick={onExplain}
            className="min-h-[32px] min-w-[64px] text-[#ff6b5c] hover:text-[#ff8a7e] text-[12px] font-bold tracking-wide px-2 py-1 rounded-md transition active:scale-95 leading-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
          >
            Retry
          </button>
        ) : onExplain && analysis.move_san ? (
          <button
            type="button"
            onClick={onExplain}
            className="min-h-[32px] min-w-[64px] text-[#a5ce76] hover:text-[#c8eba9] text-[12px] font-black tracking-wide px-2 py-1 rounded-md transition active:scale-95 leading-none cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
          >
            Explain
          </button>
        ) : null}
        {debugEnabled && onDebug && <button type="button" onClick={copyDebug} disabled={debugStatus === "Copying…"} className="text-[10px] text-[#bdbbb7] underline disabled:opacity-50">{debugStatus}</button>}
      </div>
    </div>
  );
}
