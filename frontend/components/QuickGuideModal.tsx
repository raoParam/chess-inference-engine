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
  { key: "FORCED", desc: "The only legal move available in the position." },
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
      "Every move is evaluated with Stockfish — like Réti's classic Caro-Kann queen sacrifice 9. Qd8+!! leading to forced double-check mate.",
    image: "/guide/review-brilliant.png",
    imageAlt: "Réti vs Tartakower Caro-Kann game review showing the real brilliant move Qd8+!!",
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
      "Check the eval bar, best-move arrow, multi-PV Stockfish engine lines, move tree, and settings in one clean workspace.",
    image: "/guide/analyse.png",
    imageAlt: "Annotated Chesslysis free board analysis workspace showing Eval Bar, Best Move Arrow, Engine Lines, Move Tree, and Settings",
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
    imageAlt: "Chesslysis Walnut and Merida share card preview featuring Qd8+!!",
    tips: ["Share links stay active for 3 days", "Copy or export clean .pgn anytime"],
  },
];

interface QuickGuideModalProps {
  open: boolean;
  onClose: () => void;
}

export default function QuickGuideModal({ open, onClose }: QuickGuideModalProps) {
  const [index, setIndex] = useState(0);
  const [lightbox, setLightbox] = useState<{ src: string; alt: string } | null>(null);
  const [zoom, setZoom] = useState(1);

  useEffect(() => {
    if (!open) return;
    setIndex(0);
    setLightbox(null);
    setZoom(1);
    markGuideSeen();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (lightbox) {
          setLightbox(null);
          setZoom(1);
        } else {
          onClose();
        }
      } else if (!lightbox && e.key === "ArrowRight") {
        setIndex((i) => Math.min(SLIDES.length - 1, i + 1));
      } else if (!lightbox && e.key === "ArrowLeft") {
        setIndex((i) => Math.max(0, i - 1));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, lightbox, onClose]);

  if (!open) return null;

  const slide = SLIDES[index];
  const isLast = index === SLIDES.length - 1;

  const openLightbox = (src: string, alt: string) => {
    setZoom(1);
    setLightbox({ src, alt });
  };

  return (
    <>
      <div
        className="fixed inset-0 z-[80] flex items-center justify-center bg-black/75 p-3 sm:p-4 backdrop-blur-sm"
        onClick={(e) => {
          if (e.target === e.currentTarget) onClose();
        }}
        role="dialog"
        aria-modal="true"
        aria-labelledby="quick-guide-title"
      >
        {/* Fixed height across all slides so the modal never jumps or resizes */}
        <div className="w-full max-w-xl h-[560px] sm:h-[600px] max-h-[86vh] rounded-2xl border border-[#3c3a35] bg-[#1e1d1a] p-4 sm:p-5 shadow-2xl flex flex-col gap-3 overflow-hidden">
          {/* Header */}
          <div className="flex items-start justify-between gap-3 shrink-0">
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

          <p className="text-xs sm:text-sm text-[#c5c2ba] leading-relaxed shrink-0">{slide.description}</p>

          {/* Scrollable body with hidden scrollbar (smooth touch/wheel scrolling) */}
          <div className="min-h-0 flex-1 overflow-y-auto [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden">
            {slide.kind === "image" ? (
              <div className="space-y-3">
                <button
                  type="button"
                  onClick={() => openLightbox(slide.image, slide.imageAlt)}
                  aria-label={`Zoom preview image: ${slide.title}`}
                  className="group relative block w-full rounded-xl overflow-hidden border border-[#383630] hover:border-[#81b64c] bg-[#161512] transition-colors cursor-zoom-in focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={slide.image}
                    alt={slide.imageAlt}
                    className="w-full h-auto max-h-[330px] object-contain mx-auto bg-[#161512]"
                  />
                  <span className="absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-lg bg-black/75 border border-white/15 px-2 py-1 text-[10px] font-bold text-[#e6e4de] opacity-90 group-hover:opacity-100 transition-opacity">
                    <svg className="size-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2} aria-hidden="true">
                      <circle cx="11" cy="11" r="7" />
                      <path strokeLinecap="round" d="m20 20-3.5-3.5M11 8v6M8 11h6" />
                    </svg>
                    Tap to zoom
                  </span>
                </button>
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
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pb-1">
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

          {/* Pinned Dots & Navigation */}
          <div className="flex items-center justify-between gap-3 pt-1 shrink-0 border-t border-[#312f2a]/70">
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

      {/* Full-screen zoomable image lightbox */}
      {lightbox && (
        <div
          className="fixed inset-0 z-[90] flex flex-col bg-black/95 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label="Full screen image preview"
        >
          <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-white/10 shrink-0">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                aria-label="Zoom out"
                disabled={zoom <= 1}
                onClick={() => setZoom((z) => Math.max(1, Number((z - 0.5).toFixed(1))))}
                className="size-9 grid place-items-center rounded-lg bg-[#262522] hover:bg-[#35332e] disabled:opacity-40 text-white font-bold text-lg"
              >
                −
              </button>
              <button
                type="button"
                onClick={() => setZoom(1)}
                className="min-w-[54px] h-9 rounded-lg bg-[#1e1d1a] border border-white/10 text-xs font-bold text-[#e6e4de] tabular-nums"
              >
                {Math.round(zoom * 100)}%
              </button>
              <button
                type="button"
                aria-label="Zoom in"
                disabled={zoom >= 3}
                onClick={() => setZoom((z) => Math.min(3, Number((z + 0.5).toFixed(1))))}
                className="size-9 grid place-items-center rounded-lg bg-[#262522] hover:bg-[#35332e] disabled:opacity-40 text-white font-bold text-lg"
              >
                +
              </button>
            </div>
            <button
              type="button"
              onClick={() => {
                setLightbox(null);
                setZoom(1);
              }}
              aria-label="Close full screen preview"
              className="size-9 grid place-items-center rounded-lg bg-[#262522] hover:bg-[#35332e] text-white"
            >
              <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2} aria-hidden="true">
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          <div
            className="flex-1 overflow-auto [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden flex items-center justify-center p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) {
                setLightbox(null);
                setZoom(1);
              }
            }}
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={lightbox.src}
              alt={lightbox.alt}
              style={{
                width: `${zoom * 100}%`,
                maxWidth: zoom === 1 ? "1100px" : "none",
              }}
              className="h-auto rounded-xl transition-[width] duration-150 select-none"
            />
          </div>
        </div>
      )}
    </>
  );
}
