"use client";

import React, { useEffect, useState, useCallback, useRef } from "react";
import Link from "next/link";
import { Chess } from "chess.js";
import ChessBoard from "@/components/ChessBoard";
import MoveList from "@/components/MoveList";
import MoveStrip from "@/components/MoveStrip";
import ExplanationPanel from "@/components/ExplanationPanel";
import EvalBar from "@/components/EvalBar";
import { GameAnalysisResponse, MoveAnalysis, analyzeMove, toClientPosition } from "@/lib/api";
import { getSharedEngine } from "@/lib/engine/shared";
import { useGameAnalysis } from "@/lib/useGameAnalysis";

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
  const [loaded, setLoaded] = useState<{ initial: GameAnalysisResponse; meta: any } | null>(null);
  useEffect(() => {
    let initial = DEFAULT_SAMPLE_ANALYSIS;
    let meta: any = null;
    try {
      const s = sessionStorage.getItem("current_game_analysis");
      if (s) {
        const p = JSON.parse(s);
        if (p?.moves?.length) initial = p;
      }
      const m = sessionStorage.getItem("analysis_meta");
      if (m) meta = JSON.parse(m);
    } catch {}
    setLoaded({ initial, meta });
  }, []);
  if (!loaded) return <div className="min-h-screen bg-[#161512]" />;
  return <GameReview initial={loaded.initial} meta={loaded.meta} />;
}

function GameReview({ initial, meta }: { initial: GameAnalysisResponse; meta: any }): React.JSX.Element {
  const [playerLevel, setPlayerLevel] = useState<string>(meta?.playerLevel || "intermediate");
  const [useLlm, setUseLlm] = useState<boolean>(meta?.useLlm ?? false);
  const [apiKey, setApiKey] = useState<string>(meta?.apiKey || "");
  const userProvider: string = meta?.userProvider || "gemini";
  const streamPgn: string | null = meta?.isFast && meta?.pgn ? meta.pgn : null;

  const { moves, summary, status, scan, explainState, requestExplanation } = useGameAnalysis({
    initial,
    pgn: streamPgn,
    playerLevel,
    useLlm,
    apiKey: apiKey || undefined,
    userProvider,
    engineMode: "browser",
  });

  const [selectedMoveIndex, setSelectedMoveIndex] = useState<number>(() => {
    const i = initial.moves.findIndex((m) => m.classification === "BLUNDER");
    return i >= 0 ? i : Math.max(0, initial.moves.length - 1);
  });

  useEffect(() => {
    if (status !== "done") return;
    try {
      sessionStorage.setItem("current_game_analysis", JSON.stringify({ game_id: initial.game_id, moves, summary }));
      sessionStorage.setItem("analysis_meta", JSON.stringify({ ...meta, isFast: false }));
    } catch {}
  }, [status]);

  // Move exploration state
  const [exploreMode, setExploreMode] = useState<boolean>(false);
  const [exploreFen, setExploreFen] = useState<string | null>(null);
  const [exploreResult, setExploreResult] = useState<MoveAnalysis | null>(null);
  const [exploreLastMove, setExploreLastMove] = useState<{ from: string; to: string } | undefined>(undefined);
  const [exploreLoading, setExploreLoading] = useState<"quick" | "deep" | null>(null);
  const exploreReqRef = useRef(0);
  const exploreAbortRef = useRef<AbortController | null>(null);

  const [showBest, setShowBest] = useState<boolean>(false);
  useEffect(() => { setShowBest(false); }, [selectedMoveIndex, exploreMode]);

  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");

  const currentAnalysis: MoveAnalysis | null = moves[selectedMoveIndex] || null;

  const aiWaiting =
    useLlm && !exploreMode && !!currentAnalysis && initial.game_id !== "sample-game" &&
    currentAnalysis.explanation_source !== "llm" &&
    explainState[selectedMoveIndex] !== "failed" && status !== "error";

  useEffect(() => {
    if (!useLlm || exploreMode || initial.game_id === "sample-game") return;
    void requestExplanation(selectedMoveIndex);
  }, [selectedMoveIndex, useLlm, exploreMode, status, requestExplanation]);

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

  const { fenBefore, playedSq, bestSq } = React.useMemo(() => {
    const chess = new Chess();
    for (let i = 0; i < selectedMoveIndex && i < moves.length; i++) {
      const m = moves[i];
      try {
        chess.move(m.move_san);
      } catch {
        try {
          chess.move({ from: m.move_uci.slice(0, 2), to: m.move_uci.slice(2, 4), promotion: m.move_uci.length > 4 ? m.move_uci[4] : undefined });
        } catch {}
      }
    }
    const before = chess.fen();
    const cur = moves[selectedMoveIndex];
    let played: { from: string; to: string } | undefined;
    let best: { from: string; to: string } | undefined;
    if (cur) {
      try {
        const r = new Chess(before).move(cur.move_san);
        played = { from: r.from, to: r.to };
      } catch {}
      if (cur.best_move && cur.best_move !== "?") {
        try {
          const r = new Chess(before).move(cur.best_move);
          best = { from: r.from, to: r.to };
        } catch {
          try {
            const r = new Chess(before).move({ from: cur.best_move.slice(0, 2), to: cur.best_move.slice(2, 4), promotion: cur.best_move.length > 4 ? cur.best_move[4] : undefined });
            best = { from: r.from, to: r.to };
          } catch {}
        }
      }
    }
    return { fenBefore: before, playedSq: played, bestSq: best };
  }, [moves, selectedMoveIndex]);

  const canShowBest = !exploreMode && !!bestSq && !!playedSq && (bestSq.from !== playedSq.from || bestSq.to !== playedSq.to);
  const isShowingBest = showBest && canShowBest;

  const LAST_MOVE_TINT: Record<string, string> = {
    BLUNDER: "rgba(250, 65, 45, 0.55)",
    MISTAKE: "rgba(230, 145, 44, 0.6)",
    INACCURACY: "rgba(245, 186, 49, 0.55)",
  };

  useEffect(() => () => { exploreAbortRef.current?.abort(); }, []);

  const exitExploreMode = useCallback(() => {
    getSharedEngine().stop();
    exploreReqRef.current++;
    exploreAbortRef.current?.abort();
    setExploreLoading(null);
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

        const id = ++exploreReqRef.current;
        exploreAbortRef.current?.abort();
        const ctrl = new AbortController();
        exploreAbortRef.current = ctrl;
        setExploreLoading("quick");
        const engine = getSharedEngine();
        engine.stop();
        const run = async (ms: number, stage: 1 | 2) => {
          const before = await engine.analyze(currentFen, { movetimeMs: ms });
          if (id !== exploreReqRef.current) return;
          const after = await engine.analyze(newFen, { movetimeMs: ms });
          if (id !== exploreReqRef.current) return;
          const res = await analyzeMove(currentFen, move.san, playerLevel, stage === 2 ? useLlm : false, apiKey || undefined, userProvider, "deep", ctrl.signal,
            { before: toClientPosition(before, stage), after: toClientPosition(after, stage) });
          if (id !== exploreReqRef.current) return;
          setExploreResult(res);
        };
        run(400, 1)
          .then(() => { if (id === exploreReqRef.current) setExploreLoading("deep"); return run(1500, 2); })
          .catch(() => {
            if (id !== exploreReqRef.current) return;
            setExploreLoading("quick");
            return analyzeMove(currentFen, move.san, playerLevel, false, undefined, userProvider, "quick", ctrl.signal)
              .then((quick) => {
                if (id !== exploreReqRef.current) return;
                setExploreResult(quick);
                setExploreLoading("deep");
                return analyzeMove(currentFen, move.san, playerLevel, useLlm, apiKey || undefined, userProvider, "deep", ctrl.signal).then((deep) => {
                  if (id !== exploreReqRef.current) return;
                  setExploreResult(deep);
                });
              })
              .catch(() => {});
          })
          .finally(() => { if (id === exploreReqRef.current) setExploreLoading(null); });

        return true;
      } catch {
        return false;
      }
    },
    [exploreFen, boardPosition, playerLevel, useLlm, apiKey, userProvider]
  );

  // Keyboard navigation
  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        exitExploreMode();
        setShowBest(false);
        setSelectedMoveIndex((prev) => Math.max(0, prev - 1));
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        exitExploreMode();
        setShowBest(false);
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
    setShowBest(false);
    setSelectedMoveIndex(0);
  };
  const goToPrevMove = () => {
    exitExploreMode();
    setShowBest(false);
    setSelectedMoveIndex((prev) => Math.max(0, prev - 1));
  };
  const goToNextMove = () => {
    exitExploreMode();
    setShowBest(false);
    setSelectedMoveIndex((prev) => Math.min(moves.length - 1, prev + 1));
  };
  const goToLastMove = () => {
    exitExploreMode();
    setShowBest(false);
    setSelectedMoveIndex(Math.max(0, moves.length - 1));
  };
  const handleSelectMove = (index: number) => {
    exitExploreMode();
    setShowBest(false);
    setSelectedMoveIndex(index);
  };
  const toggleOrientation = () => setBoardOrientation((prev) => (prev === "white" ? "black" : "white"));

  const displayedAnalysis = exploreMode ? exploreResult : currentAnalysis;

  return (
    <div className="min-h-screen bg-[#161512] text-[#e0deda] p-2 pb-20 md:p-4 lg:pb-6 flex flex-col items-center">
      {/* Top Header */}
      <header className="w-full max-w-6xl mb-2 md:mb-3 flex items-center justify-between border-b border-[#363430] pb-3">
        <div className="flex items-center gap-3">
          <span className="text-xl">♟️</span>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-lg font-bold tracking-tight text-white">
                Game Review
              </h1>
              {status === "streaming" && (
                <span className="flex items-center gap-1.5 text-[11px] text-[#a8a6a2]">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#81b64c] animate-pulse" />
                  {scan
                    ? `Scanning ${scan.done}/${scan.total} (pass ${scan.phase})`
                    : `Deepening analysis ${moves.filter((m) => (m.analysis_stage ?? 0) >= 2 || m.eval_source === "book").length}/${moves.length}`}
                </span>
              )}
            </div>
            <p className="text-[11px] text-[#797774] hidden md:block">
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
      <main className="w-full max-w-6xl flex flex-col gap-2 lg:grid lg:grid-cols-12 lg:gap-5 lg:items-start">
        {/* Left Column: Evaluation Bar + Chessboard + Controls */}
        <div className="contents lg:flex lg:col-span-7 lg:flex-col lg:items-center lg:bg-[#262522] lg:border lg:border-[#363430] lg:rounded-2xl lg:p-4 lg:shadow-xl">
          <div className="order-1 lg:order-none sticky top-0 z-20 bg-[#161512] pb-2 w-full flex flex-col lg:flex-row gap-2 lg:gap-3 items-stretch justify-center lg:static lg:bg-transparent lg:pb-0">
            <div className="lg:hidden">
              <EvalBar
                orientation="horizontal"
                evalBefore={exploreMode && !exploreResult ? currentAnalysis?.eval_after : displayedAnalysis?.eval_before}
                evalAfter={exploreMode && !exploreResult ? currentAnalysis?.eval_after : displayedAnalysis?.eval_after}
                classification={displayedAnalysis?.classification}
                pending={exploreMode && exploreLoading !== null}
              />
            </div>
            <div className="hidden lg:flex">
              <EvalBar
                orientation="vertical"
                evalBefore={exploreMode && !exploreResult ? currentAnalysis?.eval_after : displayedAnalysis?.eval_before}
                evalAfter={exploreMode && !exploreResult ? currentAnalysis?.eval_after : displayedAnalysis?.eval_after}
                classification={displayedAnalysis?.classification}
                pending={exploreMode && exploreLoading !== null}
              />
            </div>
            <div className="flex-1 min-w-0 w-full max-w-[min(100%,52vh)] lg:max-w-[min(100%,calc(100vh-210px))] mx-auto">
              <ChessBoard
                position={exploreMode ? (exploreFen || boardPosition) : isShowingBest ? fenBefore : boardPosition}
                lastMove={exploreMode ? exploreLastMove : isShowingBest ? undefined : lastMoveSquares}
                lastMoveColor={exploreMode || isShowingBest ? undefined : LAST_MOVE_TINT[String(currentAnalysis?.classification).toUpperCase()]}
                arrows={
                  isShowingBest && bestSq
                    ? ([
                        [bestSq.from, bestSq.to, "#81b64c"],
                        ...(playedSq && (playedSq.from !== bestSq.from || playedSq.to !== bestSq.to)
                          ? [[playedSq.from, playedSq.to, "rgba(250,65,45,0.85)"]]
                          : []),
                      ] as Array<[string, string, string]>)
                    : undefined
                }
                boardOrientation={boardOrientation}
                mode={exploreMode ? "interactive" : "review"}
                onPieceDrop={exploreMode ? handleExploreMove : undefined}
              />
            </div>
          </div>

          {/* Board Navigation Bar */}
          <div className="order-4 fixed bottom-0 inset-x-0 z-30 bg-[#262522] border-t border-[#363430] px-3 pt-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] flex items-center justify-between gap-2 text-xs lg:static lg:order-none lg:bg-transparent lg:border-t lg:px-0 lg:pb-0 lg:mt-3 lg:w-full lg:max-w-[min(100%,calc(100vh-210px))] lg:self-center lg:z-auto">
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

            <div className="hidden lg:block text-center font-mono text-xs font-semibold text-[#c3c1be]">
              {exploreMode ? (
                <span className="text-[#e6912c] flex items-center gap-1.5 font-bold">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#e6912c] animate-pulse"></span>
                  Try a move mode
                  {exploreLoading && (
                    <span className="ml-2 text-[#a8a6a2] font-normal">
                      {exploreLoading === "quick" ? "Analyzing..." : "Deepening..."}
                    </span>
                  )}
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

              {canShowBest && (
                <button
                  onClick={() => setShowBest((v) => !v)}
                  className="px-2.5 py-1 bg-[#1b1a17] hover:bg-[#312f2b] text-[#81b64c] rounded-lg border border-[#363430] transition font-bold"
                >
                  {isShowingBest ? "Back" : "Best move"}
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

        {/* Mobile MoveStrip */}
        <div className="order-2 lg:hidden">
          <MoveStrip moves={moves} selectedMoveIndex={selectedMoveIndex} onSelectMove={handleSelectMove} />
        </div>

        {/* Right Column: Game Summary Badges + Unified Explanation Panel + Move List */}
        <div className="contents lg:flex lg:flex-col lg:col-span-5 lg:gap-3.5 lg:max-h-[calc(100vh-100px)] lg:overflow-y-auto lg:pr-1">
          {/* Summary Metric Chips */}
          <div className="order-3 lg:order-none bg-[#262522] border border-[#363430] rounded-xl px-3.5 py-2.5 flex items-center justify-between shadow-sm">
            <span className="text-xs font-bold uppercase tracking-wider text-[#a8a6a2]">
              Game Review
            </span>
            <div className="flex items-center gap-2 text-xs font-bold">
              {summary.total_blunders > 0 && (
                <span className="bg-[#fa412d]/15 text-[#fa412d] border border-[#fa412d]/30 px-2 py-0.5 rounded-md">
                  {summary.total_blunders} Blunder{summary.total_blunders > 1 ? "s" : ""}
                </span>
              )}
              {summary.total_mistakes > 0 && (
                <span className="bg-[#e6912c]/15 text-[#e6912c] border border-[#e6912c]/30 px-2 py-0.5 rounded-md">
                  {summary.total_mistakes} Mistake{summary.total_mistakes > 1 ? "s" : ""}
                </span>
              )}
              {summary.total_inaccuracies > 0 && (
                <span className="bg-[#f5ba31]/15 text-[#f5ba31] border border-[#f5ba31]/30 px-2 py-0.5 rounded-md">
                  {summary.total_inaccuracies} Inaccurac{summary.total_inaccuracies > 1 ? "ies" : "y"}
                </span>
              )}
              {summary.total_blunders === 0 &&
                summary.total_mistakes === 0 &&
                summary.total_inaccuracies === 0 && (
                  <span className="bg-[#81b64c]/15 text-[#81b64c] border border-[#81b64c]/30 px-2 py-0.5 rounded-md">
                    Accurate Play
                  </span>
                )}
            </div>
          </div>

          {/* Unified Explanation Panel */}
          <div className="order-3 lg:order-none">
            <ExplanationPanel
              analysis={displayedAnalysis}
              playerLevel={playerLevel}
              onPlayerLevelChange={setPlayerLevel}
              useLlm={useLlm}
              onToggleLlm={setUseLlm}
              apiKey={apiKey}
              onApiKeyChange={setApiKey}
              onExplain={exploreMode ? undefined : () => requestExplanation(selectedMoveIndex)}
              explainState={exploreMode ? undefined : explainState[selectedMoveIndex]}
              aiWaiting={aiWaiting}
            />
          </div>

          {/* Compact Move List Score Sheet */}
          <div className="hidden lg:block rounded-xl">
            <MoveList
              moves={moves}
              selectedMoveIndex={selectedMoveIndex}
              onSelectMove={handleSelectMove}
            />
          </div>
        </div>
      </main>
    </div>
  );
}
