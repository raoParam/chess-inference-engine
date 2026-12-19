"use client";

import { useState, useMemo, useEffect, useCallback, useRef } from "react";
import { Chess, Square, Move } from "chess.js";

export type BoardInteractionMode = "review" | "interactive";
export type PromotionPieceOption = "wQ" | "wR" | "wN" | "wB" | "bQ" | "bR" | "bN" | "bB";

interface BoardInteractionsProps {
  chess: Chess;
  position: string;
  mode: BoardInteractionMode;
  onPieceDrop?: (sourceSquare: string, targetSquare: string, promotion?: "q" | "r" | "b" | "n") => boolean;
}

export function useBoardInteractions({
  chess,
  position,
  mode,
  onPieceDrop,
}: BoardInteractionsProps) {
  const [selectedSquare, setSelectedSquare] = useState<Square | null>(null);
  const [showPromotionDialog, setShowPromotionDialog] = useState<boolean>(false);
  const [promotionToSquare, setPromotionToSquare] = useState<Square | null>(null);
  const [promotionFromSquare, setPromotionFromSquare] = useState<Square | null>(null);

  // Position-scoped LRU cache for legal moves to avoid recalculation
  const legalMovesCacheRef = useRef<Map<string, Move[]>>(new Map());

  // Reset selection and promotion state when position changes
  useEffect(() => {
    setSelectedSquare(null);
    setShowPromotionDialog(false);
    setPromotionToSquare(null);
    setPromotionFromSquare(null);
  }, [position]);

  // Fast memoized legal moves retrieval per (position, square)
  const getLegalMovesForSquare = useCallback(
    (sq: Square): Move[] => {
      const cache = legalMovesCacheRef.current;
      const cacheKey = `${position}:${sq}`;
      const cached = cache.get(cacheKey);
      if (cached) return cached;

      try {
        const piece = chess.get(sq);
        if (!piece || piece.color !== chess.turn()) {
          cache.set(cacheKey, []);
          return [];
        }
        const moves = chess.moves({ square: sq, verbose: true });
        // Prevent unbound memory growth in long analysis sessions
        if (cache.size > 256) cache.clear();
        cache.set(cacheKey, moves);
        return moves;
      } catch {
        return [];
      }
    },
    [chess, position]
  );

  // Legal moves for currently selected square (instant O(1) cache lookup)
  const legalMoves = useMemo<Move[]>(() => {
    if (!selectedSquare) return [];
    return getLegalMovesForSquare(selectedSquare);
  }, [getLegalMovesForSquare, selectedSquare]);

  const isDraggablePiece = useCallback(
    ({ piece }: { piece: string }): boolean => {
      const pieceColor = piece.startsWith("w") ? "w" : "b";
      return pieceColor === chess.turn();
    },
    [chess]
  );

  const handlePromotionCheck = useCallback(
    (sourceSquare: Square, targetSquare: Square, piece: any): boolean => {
      const p = String(piece);
      const isPawn = p.endsWith("P") || p.endsWith("p");
      const isPromotionRank =
        (p.startsWith("w") && targetSquare.endsWith("8")) ||
        (p.startsWith("b") && targetSquare.endsWith("1"));
      if (isPawn && isPromotionRank) {
        // Check legality via cached moves instead of expensive re-computation
        const legal = getLegalMovesForSquare(sourceSquare);
        const isLegalTarget = legal.some((m) => m.to === targetSquare);
        if (!isLegalTarget) return false;

        return true;
      }
      return false;
    },
    [getLegalMovesForSquare]
  );

  const handlePromotionPieceSelect = useCallback(
    (
      piece?: PromotionPieceOption,
      promoteFromSquare?: Square,
      promoteToSquare?: Square
    ): boolean => {
      if (!piece) {
        setShowPromotionDialog(false);
        setPromotionToSquare(null);
        setPromotionFromSquare(null);
        return false;
      }

      const from = promoteFromSquare || promotionFromSquare;
      const to = promoteToSquare || promotionToSquare;
      setShowPromotionDialog(false);
      setPromotionToSquare(null);
      setPromotionFromSquare(null);

      if (!from || !to) return false;

      const promoChar = (piece[1] ? piece[1].toLowerCase() : "q") as "q" | "r" | "b" | "n";
      if (mode === "review") return false;

      if (onPieceDrop) {
        onPieceDrop(from, to, promoChar);
        // The controlled FEN has already been updated. Prevent the library
        // from invoking its drop callback a second time for the same move.
        return false;
      }
      return true;
    },
    [promotionFromSquare, promotionToSquare, mode, onPieceDrop]
  );

  const handlePieceDrop = useCallback(
    (sourceSquare: string, targetSquare: string, piece?: any): boolean => {
      setSelectedSquare(null);

      try {
        const pieceOnSource = chess.get(sourceSquare as Square);
        if (!pieceOnSource || pieceOnSource.color !== chess.turn()) {
          return false;
        }

        // Validate legality via cached legal moves (eliminates new Chess() instantiation)
        const legal = getLegalMovesForSquare(sourceSquare as Square);
        const isLegal = legal.some((m) => m.to === targetSquare);
        if (!isLegal) return false;

        const isPromotion =
          pieceOnSource.type === "p" &&
          ((pieceOnSource.color === "w" && targetSquare.endsWith("8")) ||
            (pieceOnSource.color === "b" && targetSquare.endsWith("1")));

        let promo: ("q" | "r" | "b" | "n") | undefined = undefined;
        if (isPromotion) {
          const pStr = String(piece || "");
          if (pStr.length >= 2) {
            const c = pStr[1].toLowerCase();
            if (c === "q" || c === "r" || c === "b" || c === "n") {
              promo = c as "q" | "r" | "b" | "n";
            }
          }
          if (!promo) promo = "q";
        }

        if (mode === "review") return false;

        if (onPieceDrop) {
          return onPieceDrop(sourceSquare, targetSquare, promo);
        }

        return false;
      } catch {
        return false;
      }
    },
    [chess, getLegalMovesForSquare, mode, onPieceDrop]
  );

  const handleSquareClick = useCallback(
    (square: Square): void => {
      if (selectedSquare) {
        if (selectedSquare === square) {
          setSelectedSquare(null);
          return;
        }

        const clickedPiece = chess.get(square);
        if (clickedPiece && clickedPiece.color === chess.turn()) {
          setSelectedSquare(square);
          return;
        }

        const isLegal = legalMoves.some((m) => m.to === square);
        if (isLegal) {
          const pieceOnSource = chess.get(selectedSquare);
          const isPromotion =
            pieceOnSource?.type === "p" &&
            ((pieceOnSource.color === "w" && square.endsWith("8")) ||
              (pieceOnSource.color === "b" && square.endsWith("1")));

          if (isPromotion && mode === "interactive") {
            setPromotionFromSquare(selectedSquare);
            setPromotionToSquare(square);
            setShowPromotionDialog(true);
            setSelectedSquare(null);
            return;
          }

          if (mode === "interactive") {
            handlePieceDrop(selectedSquare, square);
          } else {
            setSelectedSquare(null);
          }
          return;
        }

        setSelectedSquare(null);
        return;
      }

      const piece = chess.get(square);
      if (piece && piece.color === chess.turn()) {
        setSelectedSquare(square);
      }
    },
    [selectedSquare, chess, legalMoves, mode, handlePieceDrop]
  );

  // Optimized Drag Start: Avoid synchronous React updates and legal move recalculations on pointer-down.
  // If a previous click selection was active, clear it smoothly.
  const handlePieceDragBegin = useCallback(
    (_piece: string, _sourceSquare: Square): void => {
      if (selectedSquare !== null) {
        setSelectedSquare(null);
      }
    },
    [selectedSquare]
  );

  const handlePieceDragEnd = useCallback((): void => {
    if (selectedSquare !== null) {
      setSelectedSquare(null);
    }
  }, [selectedSquare]);

  return {
    selectedSquare,
    setSelectedSquare,
    legalMoves,
    showPromotionDialog,
    promotionToSquare,
    isDraggablePiece,
    handlePromotionCheck,
    handlePromotionPieceSelect,
    handlePieceDrop,
    handleSquareClick,
    handlePieceDragBegin,
    handlePieceDragEnd,
  };
}
