"use client";

import { useState, useMemo, useEffect, useLayoutEffect, useCallback, useRef } from "react";
import { Chess, Square, Move, SQUARES } from "chess.js";

export type BoardInteractionMode = "review" | "interactive";
export type PromotionPieceOption = "wQ" | "wR" | "wN" | "wB" | "bQ" | "bR" | "bN" | "bB";
type Promotion = "q" | "r" | "b" | "n";
type Premove = { from: Square; to: Square; promotion?: Promotion };
type MoveTarget = Pick<Move, "to" | "captured">;

// The opponent may change the position before a premove executes.
// Check movement geometry now and full legality when it is our turn.
function premoveTargets(chess: Chess, from: Square): MoveTarget[] {
  const piece = chess.get(from);
  if (!piece) return [];
  return SQUARES.filter((to) => {
    if (to === from) return false;
    const dx = Math.abs(to.charCodeAt(0) - from.charCodeAt(0));
    const dy = Number(to[1]) - Number(from[1]);
    const rank = Math.abs(dy);
    switch (piece.type) {
      case "p": {
        const forward = piece.color === "w" ? dy : -dy;
        return (forward === 1 && dx <= 1) ||
          (forward === 2 && dx === 0 && from[1] === (piece.color === "w" ? "2" : "7"));
      }
      case "n": return dx * rank === 2;
      case "b": return dx === rank;
      case "r": return dx === 0 || rank === 0;
      case "q": return dx === rank || dx === 0 || rank === 0;
      case "k": {
        if (dx <= 1 && rank <= 1) return true;
        const rights = chess.getCastlingRights(piece.color);
        const home = piece.color === "w" ? "1" : "8";
        return from === `e${home}` &&
          ((rights.k && to === `g${home}`) || (rights.q && to === `c${home}`));
      }
    }
  }).map((to) => ({ to, captured: chess.get(to)?.type }));
}

interface BoardInteractionsProps {
  chess: Chess;
  position: string;
  mode: BoardInteractionMode;
  premoveColor?: "white" | "black";
  premoveResetKey?: string | number;
  onPieceDrop?: (sourceSquare: string, targetSquare: string, promotion?: "q" | "r" | "b" | "n", isPremove?: boolean) => boolean;
}

export function useBoardInteractions({
  chess,
  position,
  mode,
  premoveColor,
  premoveResetKey,
  onPieceDrop,
}: BoardInteractionsProps) {
  const [selectedSquare, setSelectedSquare] = useState<Square | null>(null);
  const [showPromotionDialog, setShowPromotionDialog] = useState<boolean>(false);
  const [promotionToSquare, setPromotionToSquare] = useState<Square | null>(null);
  const [promotionFromSquare, setPromotionFromSquare] = useState<Square | null>(null);
  const [queuedPremoves, setQueuedPremoves] = useState<Premove[]>([]);
  const [suppressPremoveAnim, setSuppressPremoveAnim] = useState(false);
  const pendingRef = useRef<Premove[]>([]);
  const pendingDragPromoRef = useRef(false);
  const animTimerRef = useRef<number | null>(null);
  const dropRef = useRef(onPieceDrop);
  dropRef.current = onPieceDrop;
  const controlledColor = premoveColor ? (premoveColor === "white" ? "w" : "b") : chess.turn();
  const waiting = Boolean(premoveColor && controlledColor !== chess.turn());

  const holdAnimationOff = useCallback((ms = 400) => {
    setSuppressPremoveAnim(true);
    if (animTimerRef.current !== null) {
      window.clearTimeout(animTimerRef.current);
    }
    animTimerRef.current = window.setTimeout(() => {
      animTimerRef.current = null;
      if (pendingRef.current.length === 0) {
        setSuppressPremoveAnim(false);
      }
    }, ms);
  }, []);

  useEffect(() => {
    return () => {
      if (animTimerRef.current !== null) {
        window.clearTimeout(animTimerRef.current);
        animTimerRef.current = null;
      }
    };
  }, []);

  const cancelPremove = useCallback(() => {
    pendingRef.current = [];
    setQueuedPremoves([]);
  }, []);

  useEffect(() => {
    cancelPremove();
    setSelectedSquare(null);
    setShowPromotionDialog(false);
    setPromotionToSquare(null);
    setPromotionFromSquare(null);
  }, [premoveColor, premoveResetKey, mode, cancelPremove]);

  // Preview ALL queued premoves starting from index 0, even on the single transition
  // render when waiting flips to false right before the head premove is dispatched.
  // This prevents queued pieces from EVER snapping backwards for even one frame.
  const inputChess = useMemo(() => {
    if (!queuedPremoves.length) return chess;
    const preview = new Chess(chess.fen());
    for (let i = 0; i < queuedPremoves.length; i++) {
      const move = queuedPremoves[i];
      const piece = preview.get(move.from);
      if (!piece || piece.color !== controlledColor) break;
      if (piece.type === "k" && Math.abs(move.from.charCodeAt(0) - move.to.charCodeAt(0)) === 2) {
        const kingSide = move.to[0] === "g";
        const rookFrom = `${kingSide ? "h" : "a"}${move.from[1]}` as Square;
        const rookTo = `${kingSide ? "f" : "d"}${move.from[1]}` as Square;
        const rook = preview.remove(rookFrom);
        if (rook) preview.put(rook, rookTo);
      }
      preview.remove(move.from);
      preview.remove(move.to);
      preview.put({ color: piece.color, type: move.promotion ?? piece.type }, move.to);
    }
    return preview;
  }, [chess, queuedPremoves, controlledColor]);

  const displayPosition = useMemo(() => {
    if (inputChess === chess) return position;
    return Object.fromEntries(inputChess.board().flat().flatMap(piece => piece ? [[piece.square, `${piece.color}${piece.type.toUpperCase()}`]] : []));
  }, [inputChess, chess, position]);

  // Execute the head of the FIFO premove queue in useLayoutEffect (before browser paint)
  // so there is zero visible intermediate frame between the opponent's move and our premove.
  useLayoutEffect(() => {
    if (!pendingRef.current.length) return;
    if (!premoveColor || mode !== "interactive" || chess.isGameOver()) {
      cancelPremove();
      return;
    }
    if (waiting) return;

    const pending = pendingRef.current[0];
    if (!pending) return;

    const legal = chess.moves({ square: pending.from, verbose: true }).some(
      (move) => move.to === pending.to && move.promotion === pending.promotion
    );

    if (!legal) {
      // Any illegal premove flushes the rest of the queue immediately (Chess.com rule).
      holdAnimationOff(250);
      cancelPremove();
      return;
    }

    // Keep animations suppressed across this turn transition so react-chessboard
    // never slides queued pieces backward then forward.
    holdAnimationOff(400);

    // Pop BEFORE invoking onPieceDrop so remaining premoves stay intact through the
    // synchronous state update and are ready for the next opponent reply.
    const remaining = pendingRef.current.slice(1);
    pendingRef.current = remaining;
    setQueuedPremoves(remaining);

    const accepted = dropRef.current?.(pending.from, pending.to, pending.promotion, true);
    if (!accepted) {
      cancelPremove();
    }
  }, [chess, waiting, premoveColor, mode, cancelPremove, holdAnimationOff]);

  useEffect(() => {
    if (!queuedPremoves.length) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") cancelPremove();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [queuedPremoves.length, cancelPremove]);

  const submitMove = useCallback((from: Square, to: Square, promotion?: Promotion) => {
    if (mode === "review") return false;
    if (waiting) {
      if (pendingRef.current.length >= 5) return false;
      holdAnimationOff(400);
      const next = [...pendingRef.current, { from, to, promotion }];
      pendingRef.current = next;
      setQueuedPremoves(next);
      return true;
    }
    cancelPremove();
    return onPieceDrop?.(from, to, promotion) ?? false;
  }, [mode, waiting, onPieceDrop, cancelPremove, holdAnimationOff]);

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
    (sq: Square): MoveTarget[] => {
      if (waiting) return inputChess.get(sq)?.color === controlledColor ? premoveTargets(inputChess, sq) : [];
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
    [chess, inputChess, position, waiting, controlledColor]
  );

  // Legal moves for currently selected square (instant O(1) cache lookup)
  const legalMoves = useMemo<MoveTarget[]>(() => {
    if (!selectedSquare) return [];
    return getLegalMovesForSquare(selectedSquare);
  }, [getLegalMovesForSquare, selectedSquare]);

  const isDraggablePiece = useCallback(
    ({ piece }: { piece: string }): boolean => {
      const pieceColor = piece.startsWith("w") ? "w" : "b";
      return pieceColor === controlledColor && mode === "interactive";
    },
    [controlledColor, mode]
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

        // Open our own full-size PromotionOverlay (never react-chessboard's
        // built-in dialog, which shrinks to half width on the rightmost file).
        if (mode === "interactive") {
          pendingDragPromoRef.current = true;
          setPromotionFromSquare(sourceSquare);
          setPromotionToSquare(targetSquare);
          setShowPromotionDialog(true);
        }
        return false;
      }
      return false;
    },
    [getLegalMovesForSquare, mode]
  );

  const handlePromotionPieceSelect = useCallback(
    (
      piece?: PromotionPieceOption,
      promoteFromSquare?: Square,
      promoteToSquare?: Square
    ): boolean => {
      if (!piece) {
        pendingDragPromoRef.current = false;
        setShowPromotionDialog(false);
        setPromotionToSquare(null);
        setPromotionFromSquare(null);
        return false;
      }

      const from = promoteFromSquare || promotionFromSquare;
      const to = promoteToSquare || promotionToSquare;
      pendingDragPromoRef.current = false;
      setShowPromotionDialog(false);
      setPromotionToSquare(null);
      setPromotionFromSquare(null);

      if (!from || !to) return false;

      const promoChar = (piece[1] ? piece[1].toLowerCase() : "q") as "q" | "r" | "b" | "n";
      if (mode === "review") return false;

      if (onPieceDrop) {
        submitMove(from, to, promoChar);
        // The controlled FEN has already been updated. Prevent the library
        // from invoking its drop callback a second time for the same move.
        return false;
      }
      return true;
    },
    [promotionFromSquare, promotionToSquare, mode, onPieceDrop, submitMove]
  );

  const handlePieceDrop = useCallback(
    (sourceSquare: string, targetSquare: string, piece?: any): boolean => {
      setSelectedSquare(null);

      try {
        const pieceOnSource = inputChess.get(sourceSquare as Square);
        if (!pieceOnSource || pieceOnSource.color !== controlledColor) {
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

        if (isPromotion && pendingDragPromoRef.current) {
          pendingDragPromoRef.current = false;
          return false;
        }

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
          return submitMove(sourceSquare as Square, targetSquare as Square, promo);
        }

        return false;
      } catch {
        return false;
      }
    },
    [inputChess, getLegalMovesForSquare, mode, onPieceDrop, controlledColor, submitMove]
  );

  const handleSquareClick = useCallback(
    (square: Square): void => {
      if (selectedSquare) {
        if (selectedSquare === square) {
          setSelectedSquare(null);
          return;
        }

        const clickedPiece = inputChess.get(square);
        if (clickedPiece && clickedPiece.color === controlledColor &&
            (!waiting || !legalMoves.some((m) => m.to === square))) {
          setSelectedSquare(square);
          return;
        }

        const isLegal = legalMoves.some((m) => m.to === square);
        if (isLegal) {
          const pieceOnSource = inputChess.get(selectedSquare);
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

      const piece = inputChess.get(square);
      if (piece && piece.color === controlledColor) {
        setSelectedSquare(square);
      } else if (queuedPremoves.length) {
        cancelPremove();
      }
    },
    [selectedSquare, inputChess, legalMoves, mode, handlePieceDrop, controlledColor, waiting, queuedPremoves.length, cancelPremove]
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
    queuedPremoves,
    wasPremoveExecuted: suppressPremoveAnim,
    displayPosition,
    cancelPremove,
    setSelectedSquare,
    legalMoves,
    showPromotionDialog,
    promotionFromSquare,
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
