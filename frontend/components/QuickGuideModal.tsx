"use client";

import React, { useEffect, useState } from "react";
import { CLASSIFICATION_CONFIG } from "@/lib/constants/chessTokens";
import { REPORT_COLORS } from "@/lib/gameReport";

export const GUIDE_STORAGE_KEY = "chesslysis_guide_seen_v1";

export function hasSeenGuide(): boolean {
  if (typeof window === "undefined") return true;
  try {
    return localStorage.getItem(GUIDE_STORAGE_KEY) === "1";
  } catch {
    return true;
  }
}

export function markGuideSeen(): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(GUIDE_STORAGE_KEY, "1");
  } catch {
    // Ignore storage errors in private browsing
  }
}

const BADGE_LEGEND: Array<{ key: string; desc: string }> = [
  { key: "BRILLIANT", desc: "A sound piece sacrifice that gives a strong advantage." },
  { key: "GREAT", desc: "The only strong move in a critical position." },
  { key: "BEST", desc: "The engine's top recommended move." },
  { key: "EXCELLENT", desc: "Almost as strong as the best engine move." },
  { key: "GOOD", desc: "A solid move that keeps the position stable." },
  { key: "BOOK", desc: "A standard opening theory move." },
  { key: "INACCURACY", desc: "A small slip that gives your opponent slight edge." },
  { key: "MISTAKE", desc: "A noticeable error that hurts your position." },
  { key: "MISS", desc: "Missed an opponent's blunder or winning tactic." },
  { key: "BLUNDER", desc: "A major error losing material or the game." },
];

type GuideSlide =
  | {
      id: string;
      eyebrow: string;
      title: string;
      description: string;
      image: string;
      imageAlt: string;
      tips: string[];
      kind: "image";
    }
  | {
      id: string;
      eyebrow: string;
      title: string;
      description: string;
      kind: "legend";
    };

const SLIDES: GuideSlide[] = [
  {
    id: "review",
    kind: "image",
    eyebrow: "Game Review",
    title: "Brilliant move detection & eval graph",
    description:
      "Every move is evaluated right in your browser with Stockfish. See your accuracy, estimated game rating, and colored dots marking turning points.",
    image: "/guide/review-brilliant.png",
    imageAlt: "Chesslysis game review showing a brilliant move badge and evaluation graph",
    tips: ["Use ← / → keys to step moves", "Press F to flip the board"],
  },
  {
    id: "legend",
    kind: "legend",
    eyebrow: "Move Guide",
    title: "What each move badge means",
    description: "Every move in your game review gets a badge based on Stockfish evaluation.",
  },
  {
    id: "analyse",
    kind: "image",
    eyebrow: "Free Board & Coach",
    title: "Explore any position live",
    description:
      "Open Free Board Analysis to set up a FEN, import a PGN, check live engine lines, and ask the coach why a move works.",
    image: "/guide/analyse.png",
    imageAlt: "Chesslysis free board analysis workspace",
    tips: ["Drag or tap pieces to explore ideas", "Works with any PGN or FEN"],
  },
  {
    id: "bots",
    kind: "image",
    eyebrow: "Play vs Bots",
    title: "Practice against 4 unique bots",
    description:
      "Challenge Pippin (400), Rooki (1000), Veyra (1600), and Zerith (2400) locally, then review your match right after.",
    image: "/guide/bots.png",
    imageAlt: "Chesslysis play vs bots screen",
    tips: ["Every bot game saves to History", "Review matches in one tap"],
  },
  {
    id: "share",
    kind: "image",
    eyebrow: "Share & Export",
    title: "Share a visual review card",
    description:
      "Share a clean link with a preview card matching your board and piece theme. It highlights your brilliant move (or final move) automatically.",
    image: "/guide/share-card.png",
    imageAlt: "Chesslysis generated share card preview",
    tips: ["Share links stay active for 3 days", "Copy or export clean .pgn anytime"],
  },
];

interface QuickGuideModalProps {
  open: boolean;
  onClose: () => void;
}

export default function QuickGuideModal({ open, onClose }: QuickGuideModalProps) {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    if (!open) return;
    setIndex(0);
    markGuideSeen();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      else if (e.key === "ArrowRight") setIndex((i) => Math.min(SLIDES.length - 1, i + 1));
      else if (e.key === "ArrowLeft") setIndex((i) => Math.max(0, i - 1));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const slide = SLIDES[index];
  const isLast = index === SLIDES.length - 1;

  return (
    <div
      className="fixed inset-0 z-[80] flex items-center justify-center bg-black/75 p-3 sm:p-4 backdrop-blur-sm"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      role="dialog"
      aria-modal="true"
      aria-labelledby="quick-guide-title"
    >
      <div className="w-full max-w-xl rounded-2xl border border-[#3c3a35] bg-[#1e1d1a] p-4 sm:p-5 shadow-2xl flex flex-col gap-3.5 max-h-[86vh] overflow-hidden">
        {/* Header */}
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#a5ce76]">
              {slide.eyebrow} · {index + 1}/{SLIDES.length}
            </span>
            <h2 id="quick-guide-title" className="text-base sm:text-lg font-extrabold text-white mt-0.5 leading-snug">
              {slide.title}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close guide"
            className="size-9 grid place-items-center rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#2c2a26] transition-colors shrink-0"
          >
            <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2} aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <p className="text-xs sm:text-sm text-[#c5c2ba] leading-relaxed">{slide.description}</p>

        {/* Slide Body (scrollable internally so header & footer stay pinned) */}
        <div className="min-h-0 flex-1 overflow-y-auto pr-0.5">
        {slide.kind === "image" ? (
          <div className="space-y-3">
            <div className="rounded-xl overflow-hidden border border-[#383630] bg-[#161512]">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={slide.image}
                alt={slide.imageAlt}
                className="w-full h-auto max-h-[280px] object-cover object-top"
              />
            </div>
            <div className="flex flex-wrap gap-2">
              {slide.tips.map((tip) => (
                <span
                  key={tip}
                  className="text-[11px] font-semibold text-[#d1cec7] bg-[#262522] border border-[#383630] rounded-lg px-2.5 py-1"
                >
                  {tip}
                </span>
              ))}
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {BADGE_LEGEND.map(({ key, desc }) => {
              const cfg = CLASSIFICATION_CONFIG[key];
              return (
                <div
                  key={key}
                  className="flex items-start gap-2.5 rounded-xl bg-[#262522] border border-[#363430] p-2.5"
                >
                  <span
                    className="size-7 rounded-full grid place-items-center shrink-0 mt-0.5"
                    style={{ backgroundColor: REPORT_COLORS[key] }}
                    aria-hidden="true"
                  >
                    <span className="size-5 flex items-center justify-center">{cfg.icon}</span>
                  </span>
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-white leading-tight">{cfg.text}</div>
                    <p className="text-[11px] text-[#a8a6a2] leading-snug mt-0.5">{desc}</p>
                  </div>
                </div>
              );
            })}
          </div>
        )}
        </div>

        {/* Dots & Navigation */}
        <div className="flex items-center justify-between gap-3 pt-1">
          <button
            type="button"
            disabled={index === 0}
            onClick={() => setIndex((i) => Math.max(0, i - 1))}
            className="min-h-[40px] rounded-xl border border-[#3c3a35] bg-[#262522] hover:bg-[#312f2a] disabled:opacity-40 px-4 text-xs font-bold text-[#e0deda] transition-colors"
          >
            Back
          </button>

          <div className="flex items-center gap-1.5" role="tablist" aria-label="Guide slides">
            {SLIDES.map((s, i) => (
              <button
                key={s.id}
                type="button"
                role="tab"
                aria-selected={i === index}
                aria-label={`Slide ${i + 1}: ${s.eyebrow}`}
                onClick={() => setIndex(i)}
                className={`h-2 rounded-full transition-all ${
                  i === index ? "w-5 bg-[#81b64c]" : "w-2 bg-[#4a4842] hover:bg-[#6a675f]"
                }`}
              />
            ))}
          </div>

          <button
            type="button"
            onClick={() => (isLast ? onClose() : setIndex((i) => Math.min(SLIDES.length - 1, i + 1)))}
            className="min-h-[40px] rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-5 text-xs font-extrabold text-[#1d2817] transition-colors"
          >
            {isLast ? "Got it!" : "Next"}
          </button>
        </div>
      </div>
    </div>
  );
}
