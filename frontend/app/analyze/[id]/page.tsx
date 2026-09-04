"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { Chess } from "chess.js";
import ChessBoard from "@/components/ChessBoard";
import MoveList from "@/components/MoveList";
import ExplanationPanel from "@/components/ExplanationPanel";
import EvalBar from "@/components/EvalBar";
import { GameAnalysisResponse, MoveAnalysis, analyzeGame } from "@/lib/api";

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
  const [enginePhase, setEnginePhase] = useState<"fast" | "upgrading" | "deep">("deep");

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
        if (meta && meta.isFast && meta.pgn) {
          setEnginePhase("upgrading");
          if (meta.playerLevel) setPlayerLevel(meta.playerLevel);
          if (meta.useLlm !== undefined) setUseLlm(meta.useLlm);
          if (meta.apiKey) setApiKey(meta.apiKey);

          // Asynchronously trigger Stockfish deep analysis in background
          analyzeGame(
            meta.pgn,
            meta.playerLevel || "intermediate",
            undefined,
            meta.useLlm || false,
            meta.apiKey
          )
            .then((deepAnalysis) => {
              if (deepAnalysis && deepAnalysis.moves && deepAnalysis.moves.length > 0) {
                setGameData(deepAnalysis);
                setEnginePhase("deep");
                sessionStorage.setItem("current_game_analysis", JSON.stringify(deepAnalysis));
                sessionStorage.setItem(
                  "analysis_meta",
                  JSON.stringify({ ...meta, isFast: false })
                );
              }
            })
            .catch((err) => {
              console.warn("Background Stockfish upgrade completed with notice:", err);
              setEnginePhase("fast");
            });
        }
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

  // Keyboard navigation
  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        setSelectedMoveIndex((prev) => Math.max(0, prev - 1));
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        setSelectedMoveIndex((prev) => Math.min(moves.length - 1, prev + 1));
      }
    },
    [moves.length]
  );

  useEffect(() => {
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [handleKeyDown]);

  const goToFirstMove = () => setSelectedMoveIndex(0);
  const goToPrevMove = () => setSelectedMoveIndex((prev) => Math.max(0, prev - 1));
  const goToNextMove = () => setSelectedMoveIndex((prev) => Math.min(moves.length - 1, prev + 1));
  const goToLastMove = () => setSelectedMoveIndex(Math.max(0, moves.length - 1));
  const toggleOrientation = () => setBoardOrientation((prev) => (prev === "white" ? "black" : "white"));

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
              {/* Progressive Engine Status Indicator */}
              {enginePhase === "upgrading" && (
                <div className="inline-flex items-center gap-1.5 bg-[#1b1a17] border border-[#e6912c]/40 px-2 py-0.5 rounded-full text-[10px] font-bold text-[#e6912c]">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#e6912c] animate-pulse"></span>
                  <span>Fast Review &bull; Deep Stockfish Computing...</span>
                </div>
              )}
              {enginePhase === "deep" && (
                <div className="inline-flex items-center gap-1 bg-[#1b1a17] border border-[#81b64c]/40 px-2 py-0.5 rounded-full text-[10px] font-bold text-[#81b64c]">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#81b64c]"></span>
                  <span>Stockfish 16 Deep Review</span>
                </div>
              )}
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
              evalBefore={currentAnalysis?.eval_before}
              evalAfter={currentAnalysis?.eval_after}
              classification={currentAnalysis?.classification}
            />
            <ChessBoard
              position={boardPosition}
              lastMove={lastMoveSquares}
              boardOrientation={boardOrientation}
              mode="review"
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
              {moves.length > 0 ? (
                <>
                  Move {selectedMoveIndex + 1} of {moves.length}{" "}
                  <span className="text-[#81b64c]">({currentAnalysis?.move_san})</span>
                </>
              ) : (
                "Start Position"
              )}
            </div>

            <button
              onClick={toggleOrientation}
              className="px-2.5 py-1 bg-[#1b1a17] hover:bg-[#312f2b] text-[#a8a6a2] hover:text-white rounded-lg border border-[#363430] transition font-bold"
              title="Flip Board"
            >
              &#8644; Flip
            </button>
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
            analysis={currentAnalysis}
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
            onSelectMove={setSelectedMoveIndex}
          />
        </div>
      </main>
    </div>
  );
}
