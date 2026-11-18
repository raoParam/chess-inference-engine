import React from "react";

// Reusable classic chess.com-inspired visual theme palette
export const BOARD_THEME = {
  lightSquare: "#eeeed2", // Warm cream / light tan
  darkSquare: "#779952", // Natural muted olive green
  lastMoveFrom: "rgba(205, 210, 106, 0.45)", // Translucent yellow-green for move origin
  lastMoveTo: "rgba(205, 210, 106, 0.7)", // Prominent translucent yellow-green for destination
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
  BRILLIANT: "rgba(27, 172, 166, 0.55)",
  GREAT: "rgba(92, 139, 176, 0.55)",
  BEST: "rgba(129, 182, 76, 0.55)",
  EXCELLENT: "rgba(150, 188, 75, 0.55)",
  GOOD: "rgba(139, 153, 130, 0.55)",
  BOOK: "rgba(213, 164, 125, 0.55)",
  INACCURACY: "rgba(247, 198, 49, 0.55)",
  MISS: "rgba(235, 97, 118, 0.55)",
  MISTAKE: "rgba(255, 164, 89, 0.6)",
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
        fill="none"
        stroke="currentColor"
        strokeWidth={2.4}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="w-3.5 h-3.5 text-white"
      >
        <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z" />
        <path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z" />
      </svg>
    ),
  },
  BRILLIANT: {
    bg: "bg-[#1baca6]",
    border: "border-[#148782]/50",
    text: "Brilliant",
    label: "!!",
    title: "is brilliant",
    titleColor: "text-[#26c2a3]",
    icon: (
      <span className="font-black text-white text-[11px] sm:text-xs leading-none tracking-tighter">
        !!
      </span>
    ),
  },
  GREAT: {
    bg: "bg-[#5c8bb0]",
    border: "border-[#406a8e]/50",
    text: "Great Move",
    label: "!",
    title: "is a great move",
    titleColor: "text-[#5c8bb0]",
    icon: (
      <span className="font-black text-white text-[11px] sm:text-xs leading-none">
        !
      </span>
    ),
  },
  BEST: {
    bg: "bg-[#81b64c]",
    border: "border-[#5e8b32]/50",
    text: "Best Move",
    label: "★",
    title: "is the best move",
    titleColor: "text-[#81b64c]",
    icon: (
      <svg
        viewBox="0 0 24 24"
        fill="currentColor"
        className="w-3.5 h-3.5 text-white"
      >
        <path d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z" />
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
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={3.5}
        className="w-3.5 h-3.5 text-white"
      >
        <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
      </svg>
    ),
  },
  GOOD: {
    bg: "bg-[#8b9982]",
    border: "border-[#626e5a]/50",
    text: "Good",
    label: "✓",
    title: "is a good move",
    titleColor: "text-[#95bb4a]",
    icon: (
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={3.5}
        className="w-3.5 h-3.5 text-white"
      >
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
      <span className="font-black text-black text-[11px] sm:text-xs leading-none">
        ?!
      </span>
    ),
  },
  MISTAKE: {
    bg: "bg-[#ffa459]",
    border: "border-[#c9742f]/50",
    text: "Mistake",
    label: "?",
    title: "is a mistake",
    titleColor: "text-[#e6912c]",
    icon: (
      <span className="font-black text-white text-[11px] sm:text-xs leading-none">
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
      <span className="font-black text-white text-[11px] sm:text-xs leading-none tracking-tighter">
        ??
      </span>
    ),
  },
  MISS: {
    bg: "bg-[#eb6176]",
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
        strokeWidth={3.5}
        className="w-3.5 h-3.5 text-white"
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
