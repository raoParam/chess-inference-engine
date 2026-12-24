"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import ChessBoard from "@/components/ChessBoard";
import EvalBar from "@/components/EvalBar";
import GameReviewCard from "@/components/GameReviewCard";
import MoveTree, { type MoveTreeNode } from "@/components/MoveTree";
import { AnalysisPlayerRow, MoveNavigation } from "@/components/AnalysisWorkspace";
import ShareGameModal from "@/components/ShareGameModal";
import { LAST_MOVE_TINT } from "@/lib/constants/chessTokens";
import type { DecodedShareGame } from "@/lib/shareGame";

interface SharedGameViewerProps {
  shareId: string;
  game: DecodedShareGame;
}

export default function SharedGameViewer({ shareId, game }: SharedGameViewerProps) {
  const router = useRouter();
  const moves = game.analysis.moves;
  const fens = game.fens;

  const initialIndex = game.featured ? game.featured.index : Math.max(-1, moves.length - 1);
  const [selectedIndex, setSelectedIndex] = useState<number>(initialIndex);
  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");
  const [shareOpen, setShareOpen] = useState(false);

  const toggleOrientation = () =>
    setBoardOrientation((prev) => (prev === "white" ? "black" : "white"));

  const canPrev = selectedIndex >= 0;
  const canNext = selectedIndex < moves.length - 1;

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)) {
        return;
      }
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        setSelectedIndex((i) => Math.max(-1, i - 1));
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        setSelectedIndex((i) => Math.min(moves.length - 1, i + 1));
      } else if (e.key === "Home" || e.key === "ArrowUp") {
        e.preventDefault();
        setSelectedIndex(-1);
      } else if (e.key === "End" || e.key === "ArrowDown") {
        e.preventDefault();
        setSelectedIndex(moves.length - 1);
      } else if (e.key === "f" || e.key === "F") {
        e.preventDefault();
        toggleOrientation();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [moves.length]);

  const currentMove = selectedIndex >= 0 ? moves[selectedIndex] : null;
  const liveFen = selectedIndex >= 0 ? (fens[selectedIndex + 1] || fens[0]) : fens[0];
  const lastMoveSquares = useMemo(() => {
    if (!currentMove?.move_uci || currentMove.move_uci.length < 4) return undefined;
    return { from: currentMove.move_uci.slice(0, 2), to: currentMove.move_uci.slice(2, 4) };
  }, [currentMove]);

  const treeNodes = useMemo<MoveTreeNode[]>(
    () =>
      moves.map((m, idx) => ({
        id: `m-${idx}`,
        parentId: idx > 0 ? `m-${idx - 1}` : null,
        ply: idx + 1,
        san: m.move_san,
        classification: m.classification,
      })),
    [moves]
  );

  const handleOpenInAnalyser = () => {
    const id = `pgn-shared-${Date.now()}`;
    try {
      sessionStorage.setItem(
        "analysis_meta",
        JSON.stringify({
          gameId: id,
          pgn: game.pgn,
          isFast: true,
          white: { username: game.white.name, rating: game.white.rating, avatar: game.white.avatar },
          black: { username: game.black.name, rating: game.black.rating, avatar: game.black.avatar },
          openingName: game.openingName,
        })
      );
      router.push(`/analyse/${id}`);
    } catch {
      router.push("/analyse");
    }
  };

  return (
    <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 max-w-7xl mx-auto w-full gap-3">
      {/* Header */}
      <header className="flex items-center justify-between gap-2 pb-1 border-b border-[#363430]/70">
        <div className="flex items-center gap-2 min-w-0">
          <Link
            href="/"
            aria-label="Back to home"
            className="size-10 grid place-items-center rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors shrink-0"
          >
            <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
          </Link>
          <div className="min-w-0">
            <h1 className="text-sm sm:text-base font-bold text-white truncate">
              {game.white.name} vs {game.black.name}
            </h1>
            <p className="text-[11px] text-[#a8a6a2] truncate">
              Shared review
              {game.openingName ? ` · ${game.openingName}` : ""}
              {game.featured?.isBrilliant ? ` · Brilliant ${game.featured.san}!!` : ""}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            onClick={toggleOrientation}
            aria-label="Flip board"
            title="Flip board (F)"
            className="size-10 grid place-items-center rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors"
          >
            <svg className="size-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4" />
            </svg>
          </button>
          <button
            type="button"
            onClick={() => setShareOpen(true)}
            className="min-h-[40px] inline-flex items-center gap-1.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] px-3.5 text-xs font-extrabold text-[#1d2817] transition-colors"
          >
            <svg className="size-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2} aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
            </svg>
            Share
          </button>
        </div>
      </header>

      {/* Main grid */}
      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,560px)_minmax(0,1fr)] gap-4 items-start">
        {/* Board column */}
        <div className="flex flex-col gap-2 w-full max-w-[560px] mx-auto lg:mx-0">
          <AnalysisPlayerRow
            color={boardOrientation === "white" ? "black" : "white"}
            player={boardOrientation === "white" ? game.black : game.white}
          />
          <div className="lg:hidden w-full">
            <EvalBar
              orientation="horizontal"
              boardOrientation={boardOrientation}
              evalBefore={currentMove?.eval_before}
              evalAfter={currentMove?.eval_after ?? 0}
              classification={currentMove?.classification}
              fen={liveFen}
            />
          </div>
          <div className="flex items-stretch gap-2 w-full">
            <div className="hidden lg:flex shrink-0">
              <EvalBar
                orientation="vertical"
                boardOrientation={boardOrientation}
                evalBefore={currentMove?.eval_before}
                evalAfter={currentMove?.eval_after ?? 0}
                classification={currentMove?.classification}
                fen={liveFen}
              />
            </div>
            <div className="flex-1 min-w-0">
              <ChessBoard
                id="shared-review-board"
                position={liveFen}
                lastMove={lastMoveSquares}
                lastMoveColor={
                  currentMove?.classification
                    ? LAST_MOVE_TINT[currentMove.classification.toUpperCase()]
                    : undefined
                }
                classification={currentMove?.classification}
                badgeSquare={lastMoveSquares?.to}
                boardOrientation={boardOrientation}
                mode="review"
              />
            </div>
          </div>
          <AnalysisPlayerRow
            color={boardOrientation}
            player={boardOrientation === "white" ? game.white : game.black}
          />
          <MoveNavigation
            onPrev={() => setSelectedIndex((i) => Math.max(-1, i - 1))}
            onNext={() => setSelectedIndex((i) => Math.min(moves.length - 1, i + 1))}
            canPrev={canPrev}
            canNext={canNext}
          />
          <button
            type="button"
            onClick={handleOpenInAnalyser}
            className="w-full min-h-[44px] rounded-xl border border-[#81b64c]/40 bg-[#262522] hover:bg-[#2f2d28] px-4 py-2 text-xs font-bold text-[#a5ce76] transition-colors"
          >
            Open in Full Analyser (Stockfish + AI Coach) →
          </button>
        </div>

        {/* Report + Moves column */}
        <div className="flex flex-col gap-3 min-w-0">
          <GameReviewCard
            moves={moves}
            fens={fens}
            white={game.white}
            black={game.black}
          />
          <MoveTree
            openingName={game.openingName}
            nodes={treeNodes}
            activeId={selectedIndex >= 0 ? `m-${selectedIndex}` : null}
            onSelect={(id) => {
              if (!id) {
                setSelectedIndex(-1);
                return;
              }
              const idx = Number(id.replace("m-", ""));
              if (Number.isFinite(idx)) setSelectedIndex(idx);
            }}
          />
        </div>
      </div>

      <ShareGameModal
        open={shareOpen}
        onClose={() => setShareOpen(false)}
        pgn={game.pgn}
        moves={moves}
        fens={fens}
        white={game.white}
        black={game.black}
        openingName={game.openingName}
        result={game.result}
        precomputedShareId={shareId}
      />
    </div>
  );
}
