import React from "react";

// Reusable classic chess.com-inspired visual theme palette
export const BOARD_THEME = {
  lightSquare: "#eeeed2", // Warm cream / light tan
  darkSquare: "#779952", // Natural muted olive green
  lastMoveFrom: "rgba(205, 210, 106, 0.50)", // slightly stronger
  lastMoveTo: "rgba(205, 210, 106, 0.75)",   // stronger destination
  selectedSquare: "rgba(247, 214, 76, 0.65)", // Vibrant warm gold for active selection
  selectedSquareBorder: "inset 0 0 0 2px rgba(234, 179, 8, 0.85)", // Crisp inset border for selected square
  checkHighlight:
    "radial-gradient(ellipse at center, rgba(239, 68, 68, 0.85) 0%, rgba(220, 38, 38, 0.45) 55%, transparent 80%)",
  checkShadow: "inset 0 0 8px 2px rgba(220, 38, 38, 0.4)", // Subtle red warning glow for checked king
  legalMoveDot: "radial-gradient(circle, rgba(0, 0, 0, 0.25) 22%, transparent 23%)",
  legalCaptureRing:
    "radial-gradient(circle, transparent 54%, rgba(0, 0, 0, 0.28) 55%, rgba(0, 0, 0, 0.28) 70%, transparent 71%)",
};

export const LAST_MOVE_TINT: Record<string, string> = {
  BRILLIANT: "rgba(38, 194, 163, 0.55)",
  GREAT: "rgba(116, 155, 191, 0.55)",
  BEST: "rgba(129, 182, 76, 0.55)",
  EXCELLENT: "rgba(150, 188, 75, 0.55)",
  GOOD: "rgba(149, 183, 118, 0.55)",
  BOOK: "rgba(213, 164, 125, 0.55)",
  FORCED: "rgba(150, 175, 139, 0.55)",
  INACCURACY: "rgba(247, 198, 49, 0.55)",
  MISS: "rgba(255, 119, 105, 0.55)",
  MISTAKE: "rgba(230, 145, 44, 0.6)",
  BLUNDER: "rgba(250, 65, 45, 0.55)",
};

export interface ClassificationConfig {
  bg: string;
  border: string;
  text: string;
  label: string;
  title: string;
  titleColor: string;
  icon: React.ReactNode;
}

export const CLASSIFICATION_CONFIG: Record<string, ClassificationConfig> = {
  FORCED: {
    bg: "bg-[#96af8b]",
    border: "border-[#6f8a65]/50",
    text: "Forced Move",
    label: "→",
    title: "is forced",
    titleColor: "text-[#96af8b]",
    icon: (
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={2.8}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="w-[66%] h-[66%] text-white"
      >
        <path d="M5 12h14" />
        <path d="M13 6l6 6-6 6" />
      </svg>
    ),
  },
  BOOK: {
    bg: "bg-[#d5a47d]",
    border: "border-[#b8860b]/40",
    text: "Book Move",
    label: "📖",
    title: "is a book move",
    titleColor: "text-[#c9a46c]",
    icon: (
      <svg
        viewBox="0 0 24 24"
        fill="currentColor"
        className="w-[64%] h-[64%] text-white"
      >
        <path d="M2 4h5.5A4.5 4.5 0 0 1 11 5.7v14a5 5 0 0 0-4-1.5H2z" />
        <path d="M22 4h-5.5A4.5 4.5 0 0 0 13 5.7v14a5 5 0 0 1 4-1.5h5z" />
      </svg>
    ),
  },
  BRILLIANT: {
    bg: "bg-[#26c2a3]",
    border: "border-[#148782]/50",
    text: "Brilliant",
    label: "!!",
    title: "is brilliant",
    titleColor: "text-[#26c2a3]",
    icon: (
      <svg viewBox="0 0 24 24" fill="currentColor" className="w-[68%] h-[68%] text-white">
        <rect x="6" y="3.5" width="3.4" height="11" rx="1.7" />
        <circle cx="7.7" cy="19" r="1.9" />
        <rect x="14.6" y="3.5" width="3.4" height="11" rx="1.7" />
        <circle cx="16.3" cy="19" r="1.9" />
      </svg>
    ),
  },
  GREAT: {
    bg: "bg-[#749bbf]",
    border: "border-[#406a8e]/50",
    text: "Great Move",
    label: "!",
    title: "is a great move",
    titleColor: "text-[#749bbf]",
    icon: (
      <svg viewBox="0 0 24 24" fill="currentColor" className="w-[68%] h-[68%] text-white">
        <rect x="10.2" y="3.5" width="3.6" height="11" rx="1.8" />
        <circle cx="12" cy="19" r="2" />
      </svg>
    ),
  },
  BEST: {
    bg: "bg-[#81b64c]",
    border: "",
    text: "Best Move",
    label: "★",
    title: "is the best move",
    titleColor: "text-[#81b64c]",
    icon: (
      <svg viewBox="0 0 24 24" fill="currentColor" className="w-[64%] h-[64%] text-white">
        <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" />
      </svg>
    ),
  },
  EXCELLENT: {
    bg: "bg-[#96bc4b]",
    border: "border-[#729232]/50",
    text: "Excellent",
    label: "👍",
    title: "is excellent",
    titleColor: "text-[#81b64c]",
    icon: (
      <svg viewBox="0 0 24 24" fill="currentColor" className="w-[62%] h-[62%] text-white">
        <path d="M3 10.5C3 9.67 3.67 9 4.5 9H6.5C7.05 9 7.5 9.45 7.5 10V20C7.5 20.55 7.05 21 6.5 21H4.5C3.67 21 3 20.33 3 19.5V10.5Z" />
        <path d="M9.5 10.2L12.6 4.1C13.05 3.25 14.1 2.9 14.95 3.35C15.55 3.67 15.88 4.33 15.77 5L15.1 9H19.4C20.68 9 21.65 10.17 21.4 11.42L20.1 18.42C19.89 19.49 18.95 20.25 17.86 20.25H10.5C9.67 20.25 9 19.58 9 18.75V11.1C9 10.78 9.2 10.45 9.5 10.2Z" />
      </svg>
    ),
  },
  GOOD: {
    bg: "bg-[#95b776]",
    border: "border-[#626e5a]/50",
    text: "Good",
    label: "✓",
    title: "is a good move",
    titleColor: "text-[#95b776]",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3} className="w-[64%] h-[64%] text-white">
        <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
      </svg>
    ),
  },
  INACCURACY: {
    bg: "bg-[#f7c631]",
    border: "border-[#c49b1e]/50",
    text: "Inaccuracy",
    label: "?!",
    title: "is an inaccuracy",
    titleColor: "text-[#f5ba31]",
    icon: (
      <span className="font-black text-[#342a10] text-[1em] leading-none">
        ?!
      </span>
    ),
  },
  MISTAKE: {
    bg: "bg-[#e6912c]",
    border: "border-[#c9742f]/50",
    text: "Mistake",
    label: "?",
    title: "is a mistake",
    titleColor: "text-[#e6912c]",
    icon: (
      <span className="font-black text-white text-[1em] leading-none">
        ?
      </span>
    ),
  },
  BLUNDER: {
    bg: "bg-[#fa412d]",
    border: "border-[#bf2a19]/50",
    text: "Blunder",
    label: "??",
    title: "is a blunder",
    titleColor: "text-[#fa412d]",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.7} strokeLinecap="round" strokeLinejoin="round" className="w-[74%] h-[74%] text-white">
        <path d="M4.2 8.2C4.2 6.1 5.7 4.7 7.6 4.7C9.4 4.7 10.7 5.9 10.7 7.5C10.7 9.1 9.4 9.9 8.2 10.7C7.6 11.1 7.4 11.7 7.4 12.6" />
        <circle cx="7.4" cy="17.8" r="1.4" fill="currentColor" stroke="none" />
        <path d="M13.3 8.2C13.3 6.1 14.8 4.7 16.7 4.7C18.5 4.7 19.8 5.9 19.8 7.5C19.8 9.1 18.5 9.9 17.3 10.7C16.7 11.1 16.5 11.7 16.5 12.6" />
        <circle cx="16.5" cy="17.8" r="1.4" fill="currentColor" stroke="none" />
      </svg>
    ),
  },
  MISS: {
    bg: "bg-[#ff7769]",
    border: "border-[#b8374a]/50",
    text: "Miss",
    label: "✕",
    title: "is a miss",
    titleColor: "text-[#ff7769]",
    icon: (
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={3}
        className="w-[64%] h-[64%] text-white"
      >
        <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
      </svg>
    ),
  },
};

export const getBadgeColor = (
  classification?: string
): { bg: string; text: string; label: string } => {
  switch (classification?.toUpperCase()) {
    case "BRILLIANT":
      return { bg: "bg-[#1baca6] text-white", text: "text-[#1baca6]", label: "!!" };
    case "GREAT":
      return { bg: "bg-[#5c8bb0] text-white", text: "text-[#5c8bb0]", label: "!" };
    case "BEST":
      return { bg: "bg-[#81b64c] text-white", text: "text-[#81b64c]", label: "★" };
    case "GOOD":
      return { bg: "bg-[#81b64c]/70 text-white font-medium", text: "text-[#81b64c]", label: "✓" };
    case "INACCURACY":
      return { bg: "bg-[#f5ba31] text-[#161512] font-bold", text: "text-[#f5ba31]", label: "?!" };
    case "MISTAKE":
      return { bg: "bg-[#e6912c] text-white", text: "text-[#e6912c]", label: "?" };
    case "BLUNDER":
      return { bg: "bg-[#fa412d] text-white", text: "text-[#fa412d]", label: "??" };
    case "BOOK":
      return { bg: "bg-[#a88b58] text-white font-bold", text: "text-[#a88b58]", label: "📖" };
    case "FORCED":
      return { bg: "bg-[#96af8b] text-white font-bold", text: "text-[#96af8b]", label: "→" };
    case "EXCELLENT":
      return { bg: "bg-[#81b64c]/85 text-white", text: "text-[#81b64c]", label: "👍" };
    case "MISS":
      return { bg: "bg-[#ff7769] text-white", text: "text-[#ff7769]", label: "✕" };
    default:
      return { bg: "bg-[#363430] text-[#a8a6a2]", text: "text-[#797774]", label: "-" };
  }
};

/**
 * Optimized TouchBackend options enabling unthrottled 60Hz/120Hz native pointer & mouse movement
 * while preserving mobile touch dragging and eliminating HTML5 dragover throttling.
 */
export const TOUCH_DND_BACKEND_OPTIONS = {
  enableMouseEvents: true,
  enableTouchEvents: true,
  delayTouchStart: 0,
  delayMouseStart: 0,
  touchSlop: 3,
  ignoreContextMenu: true,
};
