"use client";
/**
 * ChessPieceSvg.tsx
 * High-quality inline SVG chess pieces based on the cburnett piece set
 * (CC BY-SA 3.0, Colin M.L. Burnett / Wikimedia Commons)
 *
 * White pieces: ivory fill (#fffff0), black stroke
 * Black pieces: near-black fill (#202020), white/light strokes
 */

import React from "react";

export type PieceColor = "w" | "b";
export type PieceType = "p" | "n" | "b" | "r" | "q" | "k";
export type PieceCode = `${PieceColor}${PieceType}`;

export interface SvgPieceProps {
  size?: number;
  className?: string;
  style?: React.CSSProperties;
}

// ─── Color tokens ────────────────────────────────────────────────────────────
const W = {
  fill: "#fffff0",
  stroke: "#000000",
  stroke2: "#000000",
  sw: 1.5,
};
const B = {
  fill: "#202020",
  stroke: "#ffffff",
  stroke2: "#a0a0a0",
  sw: 1.5,
};

// ─── WHITE PAWN ──────────────────────────────────────────────────────────────
export const WP = React.memo(function WP({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={W.fill} stroke={W.stroke} strokeWidth={W.sw} strokeLinecap="round" strokeLinejoin="round">
        <path d="M22 9c-2.21 0-4 1.79-4 4 0 .89.29 1.75.78 2.44C16.83 16.37 15.5 18.33 15.5 20.5c0 2.88 2 5.18 4.64 5.84L18.5 33h8l-1.64-6.66C27.5 25.68 29.5 23.38 29.5 20.5c0-2.17-1.33-4.13-3.28-5.06C26.71 14.75 27 13.89 27 13c0-2.21-1.79-4-4-4z" />
        <path d="M11.5 37c0 1.5 3 3 6.5 3.5V38h8v2.5c3.5-.5 6.5-2 6.5-3.5V34h-21z" />
      </g>
    </svg>
  );
});

// ─── BLACK PAWN ──────────────────────────────────────────────────────────────
export const BP = React.memo(function BP({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={B.fill} stroke={B.stroke} strokeWidth={B.sw} strokeLinecap="round" strokeLinejoin="round">
        <path d="M22 9c-2.21 0-4 1.79-4 4 0 .89.29 1.75.78 2.44C16.83 16.37 15.5 18.33 15.5 20.5c0 2.88 2 5.18 4.64 5.84L18.5 33h8l-1.64-6.66C27.5 25.68 29.5 23.38 29.5 20.5c0-2.17-1.33-4.13-3.28-5.06C26.71 14.75 27 13.89 27 13c0-2.21-1.79-4-4-4z" />
        <path d="M11.5 37c0 1.5 3 3 6.5 3.5V38h8v2.5c3.5-.5 6.5-2 6.5-3.5V34h-21z" />
      </g>
    </svg>
  );
});

// ─── WHITE KNIGHT ────────────────────────────────────────────────────────────
export const WN = React.memo(function WN({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={W.fill} stroke={W.stroke} strokeWidth={W.sw} strokeLinecap="round" strokeLinejoin="round">
        <path d="M22 10c10.5 1 16.5 8 16 29H15c0-9 10-6.5 8-21z" />
        <path d="M24 18c.38 2.91-5.55 7.37-8 9-3 2-2.82 4.34-5 4-1.042-.94 1.41-3.04 0-3-1 0 .19 1.23-1 2-1 0-4.003 1-4-4 0-2 6-12 6-12s1.89-1.9 2-3.5c-.73-.994-.5-2-.5-3 1-1 3 2.5 3 2.5h2s.78-1.992 2.5-3c1 0 1 3 1 3" />
        <path d="M9.5 25.5a.5.5 0 1 1-1 0 .5.5 0 0 1 1 0z" fill={W.stroke} stroke={W.stroke} strokeWidth={1} />
        <path d="M14.933 15.75a.5 1.5 30 1 1-.866-.5.5 1.5 30 0 1 .866.5z" fill={W.stroke} stroke={W.stroke} strokeWidth={1} />
      </g>
      <path d="M24.55 10.4l-.45 1.45.5.15c3.15 1 5.65 2.49 7.9 6.75S35.75 29.06 35.25 39l-.05.5h2.25l.05-.5c.5-10.06-.88-16.85-3.25-21.34-2.37-4.49-5.79-6.64-9.19-7.16z" fill={W.stroke} strokeWidth={0} />
    </svg>
  );
});

// ─── BLACK KNIGHT ────────────────────────────────────────────────────────────
export const BN = React.memo(function BN({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={B.fill} stroke={B.stroke} strokeWidth={B.sw} strokeLinecap="round" strokeLinejoin="round">
        <path d="M22 10c10.5 1 16.5 8 16 29H15c0-9 10-6.5 8-21z" />
        <path d="M24 18c.38 2.91-5.55 7.37-8 9-3 2-2.82 4.34-5 4-1.042-.94 1.41-3.04 0-3-1 0 .19 1.23-1 2-1 0-4.003 1-4-4 0-2 6-12 6-12s1.89-1.9 2-3.5c-.73-.994-.5-2-.5-3 1-1 3 2.5 3 2.5h2s.78-1.992 2.5-3c1 0 1 3 1 3" />
        <path d="M9.5 25.5a.5.5 0 1 1-1 0 .5.5 0 0 1 1 0z" fill={B.stroke} stroke={B.stroke} strokeWidth={1} />
        <path d="M14.933 15.75a.5 1.5 30 1 1-.866-.5.5 1.5 30 0 1 .866.5z" fill={B.stroke} stroke={B.stroke} strokeWidth={1} />
      </g>
    </svg>
  );
});

// ─── WHITE BISHOP ────────────────────────────────────────────────────────────
export const WB = React.memo(function WB({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={W.fill} stroke={W.stroke} strokeWidth={W.sw} strokeLinecap="round" strokeLinejoin="round">
        {/* Base */}
        <path d="M9 36c3.39-1 19.11-1 27 0 1.65 1.54 3 3 3 5H6c0-2 1.35-3.46 3-5z" />
        {/* Body */}
        <path d="M15 32c1.5 2.5 12 2.5 15 0V17.5c0 0-1.5-5-7.5-7.5-6 2.5-7.5 7.5-7.5 7.5V32z" />
        {/* Cross */}
        <line x1="22.5" y1="6" x2="22.5" y2="12" strokeWidth={W.sw} />
        <line x1="20" y1="9" x2="25" y2="9" strokeWidth={W.sw} />
        {/* Dot on top */}
        <circle cx="22.5" cy="14" r="2" fill={W.fill} stroke={W.stroke} strokeWidth={W.sw} />
        {/* Band */}
        <path d="M14 30 Q22.5 27 31 30" fill="none" stroke={W.stroke} strokeWidth={W.sw} />
      </g>
    </svg>
  );
});

// ─── BLACK BISHOP ────────────────────────────────────────────────────────────
export const BB = React.memo(function BB({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={B.fill} stroke={B.stroke} strokeWidth={B.sw} strokeLinecap="round" strokeLinejoin="round">
        <path d="M9 36c3.39-1 19.11-1 27 0 1.65 1.54 3 3 3 5H6c0-2 1.35-3.46 3-5z" />
        <path d="M15 32c1.5 2.5 12 2.5 15 0V17.5c0 0-1.5-5-7.5-7.5-6 2.5-7.5 7.5-7.5 7.5V32z" />
        <line x1="22.5" y1="6" x2="22.5" y2="12" strokeWidth={B.sw} />
        <line x1="20" y1="9" x2="25" y2="9" strokeWidth={B.sw} />
        <circle cx="22.5" cy="14" r="2" fill={B.stroke} stroke={B.stroke} strokeWidth={1} />
        <path d="M14 30 Q22.5 27 31 30" fill="none" stroke={B.stroke} strokeWidth={B.sw} />
      </g>
    </svg>
  );
});

// ─── WHITE ROOK ──────────────────────────────────────────────────────────────
export const WR = React.memo(function WR({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={W.fill} stroke={W.stroke} strokeWidth={W.sw} strokeLinecap="round" strokeLinejoin="round">
        {/* Merlons top */}
        <path d="M9 39h27v-3H9v3zM12 36V21.5h21V36H12zM11 14h4v-5h3v5h5v-5h3v5h5v-5h3v5l-3 3H14z" />
        {/* Shaft */}
        <path d="M34 14l-3 3H14l-3-3" />
        <path d="M12 21.5l-1.5-7.5h21L30 21.5" />
      </g>
    </svg>
  );
});

// ─── BLACK ROOK ──────────────────────────────────────────────────────────────
export const BR = React.memo(function BR({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={B.fill} stroke={B.stroke} strokeWidth={B.sw} strokeLinecap="round" strokeLinejoin="round">
        <path d="M9 39h27v-3H9v3zM12 36V21.5h21V36H12zM11 14h4v-5h3v5h5v-5h3v5h5v-5h3v5l-3 3H14z" />
        <path d="M34 14l-3 3H14l-3-3" />
        <path d="M12 21.5l-1.5-7.5h21L30 21.5" />
      </g>
    </svg>
  );
});

// ─── WHITE QUEEN ─────────────────────────────────────────────────────────────
export const WQ = React.memo(function WQ({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={W.fill} stroke={W.stroke} strokeWidth={W.sw} strokeLinejoin="round">
        {/* Crown orbs */}
        <circle cx="6" cy="12" r="2.75" />
        <circle cx="14" cy="9" r="2.75" />
        <circle cx="22.5" cy="8" r="2.75" />
        <circle cx="31" cy="9" r="2.75" />
        <circle cx="39" cy="12" r="2.75" />
        {/* Body */}
        <path d="M9 26c8.5-8.5 15-8.5 27 0l2.5-12.5L31 25l-.3-14.1-5.2 13.6-3-14.5-3 14.5-5.2-13.6L14 25 6.5 13.5z" strokeLinecap="butt" />
        <path d="M9 26c0 2 1.5 2 2.5 4 1 1.5 1 1 .5 3.5-1.5 1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.5 1 16.5 1 23 0 0 0 1.5-1 0-2.5 0 0 .5-1.5-1-2.5-.5-2.5-.5-2 .5-3.5 1-2 2.5-2 2.5-4-8.5 1.5-18.5 1.5-27 0z" />
        <path d="M11.5 30c3.5-1 18.5-1 22 0M12 33.5c4-1.5 17-1.5 21 0" fill="none" stroke={W.stroke} strokeWidth={W.sw} />
      </g>
    </svg>
  );
});

// ─── BLACK QUEEN ─────────────────────────────────────────────────────────────
export const BQ = React.memo(function BQ({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill={B.fill} stroke={B.stroke} strokeWidth={B.sw} strokeLinejoin="round">
        <circle cx="6" cy="12" r="2.75" />
        <circle cx="14" cy="9" r="2.75" />
        <circle cx="22.5" cy="8" r="2.75" />
        <circle cx="31" cy="9" r="2.75" />
        <circle cx="39" cy="12" r="2.75" />
        <path d="M9 26c8.5-8.5 15-8.5 27 0l2.5-12.5L31 25l-.3-14.1-5.2 13.6-3-14.5-3 14.5-5.2-13.6L14 25 6.5 13.5z" strokeLinecap="butt" />
        <path d="M9 26c0 2 1.5 2 2.5 4 1 1.5 1 1 .5 3.5-1.5 1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.5 1 16.5 1 23 0 0 0 1.5-1 0-2.5 0 0 .5-1.5-1-2.5-.5-2.5-.5-2 .5-3.5 1-2 2.5-2 2.5-4-8.5 1.5-18.5 1.5-27 0z" />
        <path d="M11.5 30c3.5-1 18.5-1 22 0M12 33.5c4-1.5 17-1.5 21 0" fill="none" stroke={B.stroke} strokeWidth={B.sw} />
      </g>
    </svg>
  );
});

// ─── WHITE KING ──────────────────────────────────────────────────────────────
export const WK = React.memo(function WK({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill="none" stroke={W.stroke} strokeWidth={W.sw} strokeLinecap="round" strokeLinejoin="round">
        {/* Cross */}
        <line x1="22.5" y1="11.63" x2="22.5" y2="6" />
        <line x1="20" y1="8" x2="25" y2="8" />
        {/* Crown body */}
        <path d="M22.5 25s4.5-7.5 3-10.5c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.5 3 3 10.5 3 10.5" fill={W.fill} strokeLinecap="butt" strokeLinejoin="miter" />
        {/* Robe */}
        <path d="M11.5 37c5.5 3.5 15.5 3.5 21 0v-7s9-4.5 6-10.5c-4-6.5-13.5-3.5-16 4V17s-5.5-13.5-15.5-7.5c-6 4 2 7.5 2 7.5v5.5c-2.5 7.5 6.5 10.5 2 11.5" fill={W.fill} strokeLinecap="butt" />
        <path d="M11.5 30c5.5-3 15.5-3 21 0M11.5 33.5c5.5-3 15.5-3 21 0M11.5 37c5.5-3 15.5-3 21 0" />
      </g>
    </svg>
  );
});

// ─── BLACK KING ──────────────────────────────────────────────────────────────
export const BK = React.memo(function BK({ size = 45, className, style }: SvgPieceProps) {
  return (
    <svg viewBox="0 0 45 45" width={size} height={size} xmlns="http://www.w3.org/2000/svg" className={className} style={style}>
      <g fill="none" stroke={B.stroke} strokeWidth={B.sw} strokeLinecap="round" strokeLinejoin="round">
        <line x1="22.5" y1="11.63" x2="22.5" y2="6" />
        <line x1="20" y1="8" x2="25" y2="8" />
        <path d="M22.5 25s4.5-7.5 3-10.5c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.5 3 3 10.5 3 10.5" fill={B.fill} strokeLinecap="butt" strokeLinejoin="miter" />
        <path d="M11.5 37c5.5 3.5 15.5 3.5 21 0v-7s9-4.5 6-10.5c-4-6.5-13.5-3.5-16 4V17s-5.5-13.5-15.5-7.5c-6 4 2 7.5 2 7.5v5.5c-2.5 7.5 6.5 10.5 2 11.5" fill={B.fill} strokeLinecap="butt" />
        <path d="M11.5 30c5.5-3 15.5-3 21 0M11.5 33.5c5.5-3 15.5-3 21 0M11.5 37c5.5-3 15.5-3 21 0" />
      </g>
    </svg>
  );
});

// ─── Lookup map ──────────────────────────────────────────────────────────────
export const SVG_PIECES: Record<PieceCode, React.FC<SvgPieceProps>> = {
  wp: WP,
  wn: WN,
  wb: WB,
  wr: WR,
  wq: WQ,
  wk: WK,
  bp: BP,
  bn: BN,
  bb: BB,
  br: BR,
  bq: BQ,
  bk: BK,
};
