"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { Chess } from "chess.js";
import ChessBoard from "@/components/ChessBoard";
import MoveList from "@/components/MoveList";
import ExplanationPanel from "@/components/ExplanationPanel";
import EvalBar from "@/components/EvalBar";
import { GameAnalysisResponse, MoveAnalysis, analyzeGame, analyzeMove } from "@/lib/api";

const DEFAULT_SAMPLE_ANALYSIS: GameAnalysisResponse = {
  game_id: "sample-game",
  moves: [
    {
      move_san: "e4",
      move_uci: "e2e4",
      classification: "BEST",
      eval_before: 0.2,
      eval_after: 0.3,
      eval_delta: 0.1,
      best_move: "e4",
      best_move_explanation: "Claims central space and opens bishop and queen diagonals.",
      continuation: ["e4", "e5", "Nf3"],
      position_delta: {
        move_uci: "e2e4",
        move_san: "e4",
        color: "white",
        piece_moved: "pawn",
        from_square: "e2",
        to_square: "e4",
        new_attackers_on_moved_piece: [],
        removed_attackers_on_moved_piece: [],
        new_pieces_attacked_by_move: ["d5", "f5"],
        removed_pieces_attacked_by_move: [],
        pieces_losing_defenders: [],
        pieces_gaining_defenders: [],
        opened_files: [],
        closed_files: [],
        opened_diagonals: ["f1-a6", "d1-h5"],
        closed_diagonals: [],
        mobility_delta: 5,
        king_safety_delta: 0,
        material_delta: 0,
        pins_created: [],
        forks_created: [],
        discoveries_created: [],
        checks_available: false,
        moved_piece_attacked: false,
        moved_piece_defender_count_after: 1,
        piece_moved_value: 1,
        new_isolated_pawns: [],
        new_doubled_pawns: [],
        new_passed_pawns: [],
        castling_rights_changed: false,
        is_check: false,
        is_castling: false,
        is_en_passant: false,
        is_promotion: false,
      },
      concepts_matched: [
        {
          concept_id: "develops_piece",
          confidence: "high",
          evidence: ["mobility_delta > 0"],
          disqualifiers_present: [],
        },
      ],
      reasoning_chain: [
        "Pawn moved from e2 to e4",
        "Evaluation: +0.2 → +0.3 (+0.1 pawns)",
        "Classification: BEST",
      ],
      explanation: "Good opening pawn push claiming central space and liberating the king's bishop.",
      lesson: "Control the center early in the opening.",
      explanation_source: "template",
      player_level: "intermediate",
    },
    {
      move_san: "e5",
      move_uci: "e7e5",
      classification: "BEST",
      eval_before: 0.3,
      eval_after: 0.2,
      eval_delta: -0.1,
      best_move: "e5",
      best_move_explanation: "Mirrors white and stakes black's central presence.",
      continuation: ["e5", "Nf3"],
      position_delta: {
        move_uci: "e7e5",
        move_san: "e5",
        color: "black",
        piece_moved: "pawn",
        from_square: "e7",
        to_square: "e5",
        new_attackers_on_moved_piece: [],
        removed_attackers_on_moved_piece: [],
        new_pieces_attacked_by_move: ["d4", "f4"],
        removed_pieces_attacked_by_move: [],
        pieces_losing_defenders: [],
        pieces_gaining_defenders: [],
        opened_files: [],
        closed_files: [],
        opened_diagonals: [],
        closed_diagonals: [],
        mobility_delta: 5,
        king_safety_delta: 0,
        material_delta: 0,
        pins_created: [],
        forks_created: [],
        discoveries_created: [],
        checks_available: false,
        moved_piece_attacked: false,
        moved_piece_defender_count_after: 1,
        piece_moved_value: 1,
        new_isolated_pawns: [],
        new_doubled_pawns: [],
        new_passed_pawns: [],
        castling_rights_changed: false,
        is_check: false,
        is_castling: false,
        is_en_passant: false,
        is_promotion: false,
      },
      concepts_matched: [
        {
          concept_id: "develops_piece",
          confidence: "high",
          evidence: ["mobility_delta > 0"],
          disqualifiers_present: [],
        },
      ],
      reasoning_chain: [
        "Pawn moved from e7 to e5",
        "Evaluation: +0.3 → +0.2 (-0.1 pawns)",
        "Classification: BEST",
      ],
      explanation: "Black responds symmetrically to contest central squares.",
      lesson: "Always challenge the opponent's space in the center.",
      explanation_source: "template",
      player_level: "intermediate",
    },
    {
      move_san: "Qh5",
      move_uci: "d1h5",
      classification: "BLUNDER",
      eval_before: 0.2,
      eval_after: -2.8,
      eval_delta: -3.0,
      best_move: "Nf3",
      best_move_explanation: "Develops a knight and attacks the e5 pawn safely.",
      continuation: ["Nf3", "Nc6", "Bc4"],
      position_delta: {
        move_uci: "d1h5",
        move_san: "Qh5",
        color: "white",
        piece_moved: "queen",
        from_square: "d1",
        to_square: "h5",
        new_attackers_on_moved_piece: ["black_knight_f6"],
        removed_attackers_on_moved_piece: [],
        new_pieces_attacked_by_move: ["black_pawn_e5", "black_pawn_f7"],
        removed_pieces_attacked_by_move: [],
        pieces_losing_defenders: [{ piece: "pawn", square: "d2", before: 2, after: 1 }],
        pieces_gaining_defenders: [],
        opened_files: [],
        closed_files: [],
        opened_diagonals: ["d1-h5"],
        closed_diagonals: [],
        mobility_delta: 4,
        king_safety_delta: 0,
        material_delta: 0,
        pins_created: [],
        forks_created: [],
        discoveries_created: [],
        checks_available: false,
        moved_piece_attacked: true,
        moved_piece_attacker_value: 3,
        moved_piece_defender_count_after: 0,
        piece_moved_value: 9,
        new_isolated_pawns: [],
        new_doubled_pawns: [],
        new_passed_pawns: [],
        castling_rights_changed: false,
        is_check: false,
        is_castling: false,
        is_en_passant: false,
        is_promotion: false,
      },
      concepts_matched: [
        {
          concept_id: "hanging_piece",
          confidence: "high",
          evidence: ["moved_piece_attacked == true", "moved_piece_defender_count_after == 0"],
          disqualifiers_present: [],
        },
        {
          concept_id: "premature_queen_movement",
          confidence: "high",
          evidence: ["piece_moved == queen", "moved_piece_attacked == true"],
          disqualifiers_present: [],
        },
      ],
      reasoning_chain: [
        "Queen moved from d1 to h5",
        "Knight on f6 now attacks the queen on h5",
        "The queen has no defenders on h5",
        "This move left pawn on d2 with fewer defenders",
        "Evaluation: +0.2 → -2.8 (-3.0 pawns)",
        "Classification: BLUNDER",
      ],
      explanation: "Your queen on h5 can be captured and has no protection. Early queen moves expose valuable pieces to tempo attacks.",
      lesson: "Always count attackers and defenders before leaving a piece on an aggressive square.",
      explanation_source: "template",
      player_level: "intermediate",
    },
  ],
  summary: {
    total_blunders: 1,
    total_mistakes: 0,
    total_inaccuracies: 0,
    key_moments: [],
    recurring_weaknesses: ["hanging_piece", "premature_queen_movement"],
  },
};

export default function AnalyzeGamePage(): React.JSX.Element {
  const [gameData, setGameData] = useState<GameAnalysisResponse>(DEFAULT_SAMPLE_ANALYSIS);
  const [selectedMoveIndex, setSelectedMoveIndex] = useState<number>(0);
  const [playerLevel, setPlayerLevel] = useState<string>("intermediate");
  const [useLlm, setUseLlm] = useState<boolean>(false);
  const [apiKey, setApiKey] = useState<string>("");

  const [toastMsg, setToastMsg] = useState<string | null>(null);

  // Move exploration state
  const [exploreMode, setExploreMode] = useState<boolean>(false);
  const [exploreFen, setExploreFen] = useState<string | null>(null);
  const [exploreResult, setExploreResult] = useState<MoveAnalysis | null>(null);
  const [exploreLastMove, setExploreLastMove] = useState<{ from: string; to: string } | undefined>(undefined);

  // Load from session storage on mount and trigger progressive Stockfish upgrade if applicable
  useEffect(() => {
    try {
      const stored = sessionStorage.getItem("current_game_analysis");
      if (stored) {
        const parsed = JSON.parse(stored) as GameAnalysisResponse;
        if (parsed && parsed.moves && parsed.moves.length > 0) {
          setGameData(parsed);
          const firstBlunderIdx = parsed.moves.findIndex((m) => m.classification === "BLUNDER");
          setSelectedMoveIndex(firstBlunderIdx >= 0 ? firstBlunderIdx : parsed.moves.length - 1);
        }
      }

      const rawMeta = sessionStorage.getItem("analysis_meta");
      if (rawMeta) {
        const meta = JSON.parse(rawMeta);
        const willEnter = Boolean(meta && meta.isFast && meta.pgn);
        console.log(
          `[UPGRADE_DECISION] meta.isFast: ${meta?.isFast} | Condition entered: ${willEnter} | Full meta:`,
          meta
        );

        if (willEnter) {
          const fetchStartTime = Date.now();
          console.log(
            `[FETCH_START] Calling /analyze/game in background at ${new Date(fetchStartTime).toISOString()}...`
          );

          if (meta.playerLevel) setPlayerLevel(meta.playerLevel);
          if (meta.useLlm !== undefined) setUseLlm(meta.useLlm);
          if (meta.apiKey) setApiKey(meta.apiKey);

          // Asynchronously trigger Stockfish deep analysis in background
          setToastMsg("Refining with deeper analysis...");
          setTimeout(() => {
            setToastMsg((prev) => (prev === "Refining with deeper analysis..." ? null : prev));
          }, 3000);

          analyzeGame(
            meta.pgn,
            meta.playerLevel || "intermediate",
            undefined,
            meta.useLlm || false,
            meta.apiKey,
            meta.userProvider || "gemini"
          )
            .then((deepAnalysis) => {
              const elapsedMs = Date.now() - fetchStartTime;
              console.log(
                `[FETCH_RESOLVED] /analyze/game resolved successfully! Elapsed time: ${elapsedMs}ms (${(elapsedMs / 1000).toFixed(2)}s). Total moves: ${deepAnalysis?.moves?.length}`
              );
              if (deepAnalysis && deepAnalysis.moves && deepAnalysis.moves.length > 0) {
                setGameData(deepAnalysis);
                sessionStorage.setItem("current_game_analysis", JSON.stringify(deepAnalysis));
                sessionStorage.setItem(
                  "analysis_meta",
                  JSON.stringify({ ...meta, isFast: false })
                );
                setToastMsg("Analysis updated");
                setTimeout(() => {
                  setToastMsg((prev) => (prev === "Analysis updated" ? null : prev));
                }, 3000);
              }
            })
            .catch((err) => {
              const elapsedMs = Date.now() - fetchStartTime;
              console.error(
                `[FETCH_ERROR] /analyze/game failed after ${elapsedMs}ms (${(elapsedMs / 1000).toFixed(2)}s):`,
                err
              );
              console.warn("Background Stockfish upgrade completed with notice:", err);
            });
        } else {
          console.log(
            `[UPGRADE_DECISION] Skipped background /analyze/game call (isFast is false or pgn missing).`
          );
        }
      } else {
        console.log("[UPGRADE_DECISION] No analysis_meta found in sessionStorage.");
      }
    } catch {
      // Fallback to sample
    }
  }, []);

  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");

  const moves = gameData.moves || [];
  const currentAnalysis: MoveAnalysis | null = moves[selectedMoveIndex] || null;

  // Compute FEN position and highlight squares by replaying moves up to selectedMoveIndex
  const { boardPosition, lastMoveSquares } = React.useMemo(() => {
    const chess = new Chess();
    let lastMove: { from: string; to: string } | undefined = undefined;

    for (let i = 0; i <= selectedMoveIndex && i < moves.length; i++) {
      const m = moves[i];
      try {
        const res = chess.move(m.move_san);
        if (res) {
          lastMove = { from: res.from, to: res.to };
        }
      } catch {
        try {
          const res = chess.move(m.move_uci);
          if (res) {
            lastMove = { from: res.from, to: res.to };
          }
        } catch {
          // Ignore parse errors on replay
        }
      }
    }

    return {
      boardPosition: chess.fen(),
      lastMoveSquares: lastMove,
    };
  }, [moves, selectedMoveIndex]);

  const exitExploreMode = useCallback(() => {
    setExploreMode(false);
    setExploreFen(null);
    setExploreResult(null);
    setExploreLastMove(undefined);
  }, []);

  // Handle interactive piece drop when exploring custom moves
  const handleExploreMove = useCallback(
    (sourceSquare: string, targetSquare: string): boolean => {
      try {
        const currentFen = exploreFen || boardPosition;
        const tempGame = new Chess(currentFen === "start" ? undefined : currentFen);

        const pieceOnSource = tempGame.get(sourceSquare as any);
        const isPromotion =
          pieceOnSource?.type === "p" &&
          ((pieceOnSource.color === "w" && targetSquare.endsWith("8")) ||
           (pieceOnSource.color === "b" && targetSquare.endsWith("1")));

        const move = tempGame.move({
          from: sourceSquare,
          to: targetSquare,
          promotion: isPromotion ? "q" : undefined,
        });

        if (!move) return false;

        const newFen = tempGame.fen();
        setExploreFen(newFen);
        setExploreLastMove({ from: sourceSquare, to: targetSquare });

        analyzeMove(
          currentFen,
          move.san,
          playerLevel,
          useLlm,
          apiKey || undefined
        )
          .then((res) => {
            setExploreResult(res);
          })
          .catch((err) => {
            console.warn("Custom move analysis failed:", err);
          });

        return true;
      } catch {
        return false;
      }
    },
    [exploreFen, boardPosition, playerLevel, useLlm, apiKey]
  );

  // Keyboard navigation
  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        exitExploreMode();
        setSelectedMoveIndex((prev) => Math.max(0, prev - 1));
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        exitExploreMode();
        setSelectedMoveIndex((prev) => Math.min(moves.length - 1, prev + 1));
      }
    },
    [moves.length, exitExploreMode]
  );

  useEffect(() => {
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [handleKeyDown]);

  const goToFirstMove = () => {
    exitExploreMode();
    setSelectedMoveIndex(0);
  };
  const goToPrevMove = () => {
    exitExploreMode();
    setSelectedMoveIndex((prev) => Math.max(0, prev - 1));
  };
  const goToNextMove = () => {
    exitExploreMode();
    setSelectedMoveIndex((prev) => Math.min(moves.length - 1, prev + 1));
  };
  const goToLastMove = () => {
    exitExploreMode();
    setSelectedMoveIndex(Math.max(0, moves.length - 1));
  };
  const handleSelectMove = (index: number) => {
    exitExploreMode();
    setSelectedMoveIndex(index);
  };
  const toggleOrientation = () => setBoardOrientation((prev) => (prev === "white" ? "black" : "white"));

  const displayedAnalysis = exploreMode && exploreResult ? exploreResult : currentAnalysis;

  return (
    <div className="min-h-screen bg-[#161512] text-[#e0deda] p-4 md:p-6 flex flex-col items-center">
      {/* Top Header */}
      <header className="w-full max-w-6xl mb-4 flex items-center justify-between border-b border-[#363430] pb-3">
        <div className="flex items-center gap-3">
          <span className="text-xl">♟️</span>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-bold tracking-tight text-white">
                Game Review
              </h1>
            </div>
            <p className="text-[11px] text-[#797774]">
              Navigate using <kbd className="bg-[#1b1a17] px-1 py-0.2 rounded border border-[#363430] font-mono text-[#a8a6a2]">&larr;</kbd> <kbd className="bg-[#1b1a17] px-1 py-0.2 rounded border border-[#363430] font-mono text-[#a8a6a2]">&rarr;</kbd> keys
            </p>
          </div>
        </div>

        <Link
          href="/"
          className="text-xs bg-[#262522] hover:bg-[#312f2b] text-[#c3c1be] hover:text-white px-3 py-1.5 rounded-lg border border-[#363430] transition font-semibold"
        >
          &larr; New Game
        </Link>
      </header>

      {/* Main Container: Left (Board + Controls) | Right (Explanation + MoveList) */}
      <main className="w-full max-w-6xl grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left Column: Evaluation Bar + Chessboard + Controls */}
        <div className="lg:col-span-7 flex flex-col items-center bg-[#262522] border border-[#363430] rounded-2xl p-4 shadow-xl">
          <div className="w-full flex gap-3 items-center justify-center">
            <EvalBar
              evalBefore={displayedAnalysis?.eval_before}
              evalAfter={displayedAnalysis?.eval_after}
              classification={displayedAnalysis?.classification}
            />
            <ChessBoard
              position={exploreMode ? (exploreFen || boardPosition) : boardPosition}
              lastMove={exploreMode ? exploreLastMove : lastMoveSquares}
              boardOrientation={boardOrientation}
              mode={exploreMode ? "interactive" : "review"}
              onPieceDrop={exploreMode ? handleExploreMove : undefined}
            />
          </div>

          {/* Board Navigation Bar */}
          <div className="w-full max-w-[520px] mt-3 pt-3 border-t border-[#363430] flex items-center justify-between text-xs">
            <div className="flex items-center gap-1 bg-[#1b1a17] p-1 rounded-lg border border-[#363430]">
              <button
                onClick={goToFirstMove}
                disabled={selectedMoveIndex === 0}
                className="px-2.5 py-1 rounded text-[#a8a6a2] hover:text-white hover:bg-[#262522] disabled:opacity-30 disabled:hover:bg-transparent font-bold transition"
                title="First Move"
              >
                |&larr;
              </button>
              <button
                onClick={goToPrevMove}
                disabled={selectedMoveIndex === 0}
                className="px-3 py-1 rounded text-[#a8a6a2] hover:text-white hover:bg-[#262522] disabled:opacity-30 disabled:hover:bg-transparent font-bold transition"
                title="Previous Move (Left Arrow)"
              >
                &larr;
              </button>
              <button
                onClick={goToNextMove}
                disabled={selectedMoveIndex >= moves.length - 1}
                className="px-3 py-1 rounded text-[#a8a6a2] hover:text-white hover:bg-[#262522] disabled:opacity-30 disabled:hover:bg-transparent font-bold transition"
                title="Next Move (Right Arrow)"
              >
                &rarr;
              </button>
              <button
                onClick={goToLastMove}
                disabled={selectedMoveIndex >= moves.length - 1}
                className="px-2.5 py-1 rounded text-[#a8a6a2] hover:text-white hover:bg-[#262522] disabled:opacity-30 disabled:hover:bg-transparent font-bold transition"
                title="Last Move"
              >
                &rarr;|
              </button>
            </div>

            <div className="text-center font-mono text-xs font-semibold text-[#c3c1be]">
              {exploreMode ? (
                <span className="text-[#e6912c] flex items-center gap-1.5 font-bold">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#e6912c] animate-pulse"></span>
                  Try a move mode
                </span>
              ) : moves.length > 0 ? (
                <>
                  Move {selectedMoveIndex + 1} of {moves.length}{" "}
                  <span className="text-[#81b64c]">({currentAnalysis?.move_san})</span>
                </>
              ) : (
                "Start Position"
              )}
            </div>

            <div className="flex items-center gap-1.5">
              {!exploreMode ? (
                <button
                  onClick={() => {
                    setExploreMode(true);
                    setExploreFen(boardPosition);
                    setExploreResult(null);
                    setExploreLastMove(undefined);
                  }}
                  className="px-2.5 py-1 bg-[#81b64c]/20 hover:bg-[#81b64c]/30 text-[#81b64c] hover:text-white rounded-lg border border-[#81b64c]/40 transition font-bold"
                  title="Try a move from this position"
                >
                  💡 Try a move
                </button>
              ) : (
                <button
                  onClick={exitExploreMode}
                  className="px-2.5 py-1 bg-[#fa412d]/20 hover:bg-[#fa412d]/30 text-[#fa412d] hover:text-white rounded-lg border border-[#fa412d]/40 transition font-bold"
                  title="Exit / Back to game"
                >
                  &larr; Back to game
                </button>
              )}

              <button
                onClick={toggleOrientation}
                className="px-2.5 py-1 bg-[#1b1a17] hover:bg-[#312f2b] text-[#a8a6a2] hover:text-white rounded-lg border border-[#363430] transition font-bold"
                title="Flip Board"
              >
                &#8644; Flip
              </button>
            </div>
          </div>
        </div>

        {/* Right Column: Game Summary Badges + Unified Explanation Panel + Move List */}
        <div className="lg:col-span-5 flex flex-col gap-3.5">
          {/* Summary Metric Chips */}
          <div className="bg-[#262522] border border-[#363430] rounded-xl px-3.5 py-2.5 flex items-center justify-between shadow-sm">
            <span className="text-xs font-bold uppercase tracking-wider text-[#a8a6a2]">
              Game Review
            </span>
            <div className="flex items-center gap-2 text-xs font-bold">
              {gameData.summary.total_blunders > 0 && (
                <span className="bg-[#fa412d]/15 text-[#fa412d] border border-[#fa412d]/30 px-2 py-0.5 rounded-md">
                  {gameData.summary.total_blunders} Blunder{gameData.summary.total_blunders > 1 ? "s" : ""}
                </span>
              )}
              {gameData.summary.total_mistakes > 0 && (
                <span className="bg-[#e6912c]/15 text-[#e6912c] border border-[#e6912c]/30 px-2 py-0.5 rounded-md">
                  {gameData.summary.total_mistakes} Mistake{gameData.summary.total_mistakes > 1 ? "s" : ""}
                </span>
              )}
              {gameData.summary.total_inaccuracies > 0 && (
                <span className="bg-[#f5ba31]/15 text-[#f5ba31] border border-[#f5ba31]/30 px-2 py-0.5 rounded-md">
                  {gameData.summary.total_inaccuracies} Inaccurac{gameData.summary.total_inaccuracies > 1 ? "ies" : "y"}
                </span>
              )}
              {gameData.summary.total_blunders === 0 &&
                gameData.summary.total_mistakes === 0 &&
                gameData.summary.total_inaccuracies === 0 && (
                  <span className="bg-[#81b64c]/15 text-[#81b64c] border border-[#81b64c]/30 px-2 py-0.5 rounded-md">
                    Accurate Play
                  </span>
                )}
            </div>
          </div>

          {/* Unified Explanation Panel */}
          <ExplanationPanel
            analysis={displayedAnalysis}
            playerLevel={playerLevel}
            onPlayerLevelChange={setPlayerLevel}
            useLlm={useLlm}
            onToggleLlm={setUseLlm}
            apiKey={apiKey}
            onApiKeyChange={setApiKey}
          />

          {/* Compact Move List Score Sheet */}
          <MoveList
            moves={moves}
            selectedMoveIndex={selectedMoveIndex}
            onSelectMove={handleSelectMove}
          />
        </div>
      </main>

      {/* Non-blocking Transient Notification Toast */}
      {toastMsg && (
        <div className="fixed bottom-5 right-5 z-50 pointer-events-none flex items-center gap-2 bg-[#262522] border border-[#363430] text-[#e0deda] px-3.5 py-2 rounded-xl shadow-2xl text-xs font-semibold">
          <span className="w-2 h-2 rounded-full bg-[#81b64c] animate-pulse"></span>
          <span>{toastMsg}</span>
        </div>
      )}
    </div>
  );
}
