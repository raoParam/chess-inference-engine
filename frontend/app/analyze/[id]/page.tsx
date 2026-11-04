"use client";

import React, { useEffect, useState, useCallback, useRef } from "react";
import Link from "next/link";
import { Chess } from "chess.js";
import ChessBoard from "@/components/ChessBoard";
import MoveList from "@/components/MoveList";
import MoveStrip from "@/components/MoveStrip";
import ExplanationPanel from "@/components/ExplanationPanel";
import EvalBar from "@/components/EvalBar";
import SettingsSheet from "@/components/SettingsSheet";
import AnalysisLines from "@/components/AnalysisLines";
import { GameAnalysisResponse, MoveAnalysis, analyzeMove, explainMove, toClientPosition } from "@/lib/api";
import { getSharedEngine } from "@/lib/engine/shared";
import { useGameAnalysis } from "@/lib/useGameAnalysis";
import { useLiveAnalysis } from "@/lib/useLiveAnalysis";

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

function extractPgnResult(pgn?: string): string | null {
  if (!pgn) return null;
  const headerMatch = pgn.match(/\[Result\s+["'](1-0|0-1|1\/2-1\/2|½-½|\*)["']\]/i);
  if (headerMatch && headerMatch[1] && headerMatch[1] !== "*") {
    return headerMatch[1] === "½-½" ? "1/2-1/2" : headerMatch[1];
  }
  const endMatch = pgn.trim().match(/(?:^|\s)(1-0|0-1|1\/2-1\/2|½-½)\s*$/);
  if (endMatch && endMatch[1]) {
    return endMatch[1] === "½-½" ? "1/2-1/2" : endMatch[1];
  }
  return null;
}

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
  const [showSettings, setShowSettings] = useState(false);
  const userProvider: string = meta?.userProvider || "gemini";
  const streamPgn: string | null = meta?.isFast && meta?.pgn ? meta.pgn : null;

  const [multipv, setMultipv] = useState<number>(2);
  const [movetimeMs, setMovetimeMs] = useState<number>(3000);
  const [analysisOn, setAnalysisOn] = useState<boolean>(true);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("mw_engine_settings");
      if (saved) {
        const parsed = JSON.parse(saved);
        const parsedMpv = Math.min(3, Math.max(1, Number(parsed.multipv) || 2));
        setMultipv(parsedMpv);
        const validMs = [1000, 3000, 5000, 10000];
        const parsedMs = validMs.includes(Number(parsed.movetimeMs)) ? Number(parsed.movetimeMs) : 3000;
        setMovetimeMs(parsedMs);
        if (typeof parsed.analysisOn === "boolean") setAnalysisOn(parsed.analysisOn);
      }
    } catch {}
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem("mw_engine_settings", JSON.stringify({ multipv, movetimeMs, analysisOn }));
    } catch {}
  }, [multipv, movetimeMs, analysisOn]);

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
  const [exploreBaseFen, setExploreBaseFen] = useState<string | null>(null);
  const [exploreExplain, setExploreExplain] = useState<"idle" | "loading" | "failed">("idle");
  const exploreReqRef = useRef(0);
  const exploreAbortRef = useRef<AbortController | null>(null);

  const [showBest, setShowBest] = useState<boolean>(false);
  useEffect(() => { setShowBest(false); }, [selectedMoveIndex, exploreMode]);

  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");

  const currentAnalysis: MoveAnalysis | null = moves[selectedMoveIndex] || null;

  const aiWaiting = explainState[selectedMoveIndex] === "loading" || (exploreMode && exploreExplain === "loading");

  // Compute FEN position and highlight squares by replaying moves up to selectedMoveIndex
  const { boardPosition, lastMoveSquares, isRepetition, isDraw } = React.useMemo(() => {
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
      isRepetition: typeof chess.isThreefoldRepetition === "function" ? chess.isThreefoldRepetition() : false,
      isDraw: typeof chess.isDraw === "function" ? chess.isDraw() : false,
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

  const liveFen = exploreMode ? (exploreFen || boardPosition) : showBest ? fenBefore : boardPosition;

  const pgnResult = React.useMemo(() => extractPgnResult(meta?.pgn), [meta?.pgn]);

  const gameResult = React.useMemo(() => {
    try {
      const c = new Chess(liveFen);
      if (c.isCheckmate()) {
        return c.turn() === "w" ? "0-1" : "1-0";
      }
      if (c.isDraw() || c.isStalemate() || c.isInsufficientMaterial()) {
        return "1/2-1/2";
      }
    } catch {}

    if (!exploreMode) {
      if (isRepetition || isDraw) {
        return "1/2-1/2";
      }
      if (selectedMoveIndex === moves.length - 1 && pgnResult) {
        return pgnResult;
      }
    }

    return undefined;
  }, [liveFen, exploreMode, isRepetition, isDraw, selectedMoveIndex, moves.length, pgnResult]);

  const scanning = status === "streaming" || scan !== null;
  const { lines: liveLines, depth: liveDepth } = useLiveAnalysis(liveFen, {
    enabled: analysisOn && !scanning,
    multipv,
    movetimeMs,
  });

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
    setExploreExplain("idle");
  }, []);

  // Handle interactive piece drop when exploring custom moves
  const handleExploreMove = useCallback(
    (sourceSquare: string, targetSquare: string): boolean => {
      try {
        const currentFen = liveFen;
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

        if (!exploreMode) setExploreMode(true);
        setShowBest(false);
        setExploreBaseFen(currentFen);
        setExploreExplain("idle");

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
          const res = await analyzeMove(currentFen, move.san, playerLevel, false, apiKey || undefined, userProvider, "deep", ctrl.signal,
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
                return analyzeMove(currentFen, move.san, playerLevel, false, apiKey || undefined, userProvider, "deep", ctrl.signal).then((deep) => {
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
    [liveFen, exploreMode, playerLevel, apiKey, userProvider]
  );

  const explainExplored = async () => {
    if (!exploreResult || !exploreBaseFen) return;
    const id = exploreReqRef.current;
    setExploreExplain("loading");
    try {
      const res = await explainMove(exploreResult, exploreBaseFen, playerLevel, apiKey || undefined, userProvider);
      if (id !== exploreReqRef.current) return;
      if (res && res.explanation && res.explanation_source === "llm") {
        setExploreResult((prev) => prev ? { ...prev, explanation: res.explanation, lesson: res.lesson || prev.lesson, explanation_source: "llm" } : prev);
        setExploreExplain("idle");
      } else setExploreExplain("failed");
    } catch {
      if (id === exploreReqRef.current) setExploreExplain("failed");
    }
  };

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
    <div className="h-dvh overflow-hidden bg-[#161512] text-[#e0deda] flex flex-col">
      <header className="h-[7dvh] min-h-[44px] shrink-0 px-3 flex items-center justify-between border-b border-[#363430]">
        <Link href="/" aria-label="Back" className="p-1 text-xl text-white">←</Link>
        <div className="flex flex-col items-center leading-tight">
          <h1 className="text-[clamp(14px,2.2dvh,18px)] font-bold text-white">Analysis</h1>
          {(scan || exploreLoading) && (
            <span className="text-[9px] text-[#a8a6a2]">
              {exploreLoading ? (exploreLoading === "quick" ? "Analyzing..." : "Deepening...") : `Scanning ${scan!.done}/${scan!.total}`}
            </span>
          )}
        </div>
        <div className="flex items-center gap-0.5">
          {exploreMode && (
            <button
              onClick={exitExploreMode}
              title="Back to game"
              aria-label="Back to game"
              className="w-8 h-8 rounded-lg text-base bg-[#81b64c]/30 ring-1 ring-[#81b64c]"
            >
              ↩
            </button>
          )}
          {canShowBest && (
            <button
              onClick={() => setShowBest((v) => !v)}
              title="Best move"
              aria-label="Best move"
              className={`w-8 h-8 rounded-lg text-base ${showBest ? "bg-[#81b64c]/30 ring-1 ring-[#81b64c]" : ""}`}
            >
              ⭐
            </button>
          )}
          <button onClick={toggleOrientation} title="Flip board" aria-label="Flip board" className="w-8 h-8 rounded-lg text-base">⇄</button>
          <button onClick={() => setShowSettings(true)} title="Settings" aria-label="Settings" className="w-8 h-8 rounded-lg text-base">⚙️</button>
        </div>
      </header>

      <main className="flex-1 min-h-0 w-full max-w-6xl mx-auto px-3 py-2 flex flex-col gap-2.5 lg:grid lg:grid-cols-12 lg:gap-4 lg:py-3 lg:items-start">
        <section className="shrink-0 lg:col-start-8 lg:col-span-5 lg:row-start-2">
          <AnalysisLines fen={liveFen} lines={liveLines} depth={liveDepth} multipv={multipv} enabled={analysisOn} waiting={scanning} />
        </section>
        <section className="h-[clamp(104px,13dvh,150px)] shrink-0 lg:h-44 lg:col-start-8 lg:col-span-5 lg:row-start-1">
          <ExplanationPanel
            analysis={displayedAnalysis}
            onExplain={scanning ? undefined : exploreMode ? explainExplored : () => requestExplanation(selectedMoveIndex)}
            explainState={exploreMode ? (exploreExplain === "idle" ? undefined : exploreExplain) : explainState[selectedMoveIndex]}
            aiWaiting={aiWaiting}
            emptyText={exploreMode ? "Analyzing your move..." : "Select a move"}
            fen={liveFen}
            gameResult={gameResult}
            liveMate={liveLines[0]?.mate}
          />
        </section>
        <div className="flex-1 min-h-0 flex flex-col justify-start gap-2 lg:contents">
          <section className="shrink-0 flex flex-col items-center gap-2 lg:gap-1 lg:col-start-1 lg:col-span-7 lg:row-start-1 lg:row-span-3">
            <div className="w-[min(calc(100vw-1.5rem),calc(93dvh-295px))] lg:w-[min(100%,calc(100dvh-130px))]">
              <EvalBar
                orientation="horizontal"
                evalBefore={exploreMode && !exploreResult ? currentAnalysis?.eval_after : displayedAnalysis?.eval_before}
                evalAfter={exploreMode && !exploreResult ? currentAnalysis?.eval_after : displayedAnalysis?.eval_after}
                classification={displayedAnalysis?.classification}
                pending={exploreMode && exploreLoading !== null}
                fen={liveFen}
                gameResult={gameResult}
                liveMate={liveLines[0]?.mate}
                continuation={displayedAnalysis?.continuation}
              />
            </div>
            <div className="w-[min(calc(100vw-1.5rem),calc(93dvh-295px))] lg:w-[min(100%,calc(100dvh-130px))] aspect-square">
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
                mode="interactive"
                onPieceDrop={handleExploreMove}
              />
            </div>
          </section>
          <section className="h-[44px] shrink-0 lg:hidden">
            <MoveStrip
              moves={moves}
              selectedMoveIndex={selectedMoveIndex}
              onSelectMove={handleSelectMove}
              onPrev={goToPrevMove}
              onNext={goToNextMove}
              canPrev={selectedMoveIndex > 0}
              canNext={selectedMoveIndex < moves.length - 1}
            />
          </section>
        </div>
        <section className="hidden lg:block lg:col-start-8 lg:col-span-5 lg:row-start-3 max-h-[calc(100dvh-420px)] overflow-y-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          <MoveList
            moves={moves}
            selectedMoveIndex={selectedMoveIndex}
            onSelectMove={handleSelectMove}
          />
        </section>
      </main>

      <SettingsSheet
        open={showSettings}
        onClose={() => setShowSettings(false)}
        useLlm={useLlm}
        onToggleLlm={setUseLlm}
        multipv={multipv}
        onMultipvChange={setMultipv}
        movetimeMs={movetimeMs}
        onMovetimeChange={setMovetimeMs}
        analysisOn={analysisOn}
        onAnalysisOnChange={setAnalysisOn}
      />
    </div>
  );
}
