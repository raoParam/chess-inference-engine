"use client";

import React, { useEffect, useState, useCallback, useRef } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Chess, Square } from "chess.js";
import ChessBoard from "@/components/ChessBoard";
import MoveList from "@/components/MoveList";
import MoveStrip from "@/components/MoveStrip";
import ExplanationPanel from "@/components/ExplanationPanel";
import EvalBar from "@/components/EvalBar";
import SettingsSheet from "@/components/SettingsSheet";
import AnalysisLines from "@/components/AnalysisLines";
import NavigationShell from "@/components/NavigationShell";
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
      classification: "BOOK",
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
        "Classification: BOOK",
      ],
      explanation: "Good opening pawn push claiming central space and liberating the king's bishop.",
      lesson: "Control the center early in the opening.",
      explanation_source: "template",
    },
  ],
  summary: {
    total_blunders: 0,
    total_mistakes: 0,
    total_inaccuracies: 0,
    key_moments: [],
    recurring_weaknesses: [],
  },
};

function extractPgnResult(pgn?: string): string | null {
  if (!pgn) return null;
  const headerMatch = pgn.match(/\[Result\s+["'](1-0|0-1|1\/2-1\/2|½-½|\*)["']\]/i);
  if (headerMatch && headerMatch[1] && headerMatch[1] !== "*") {
    return headerMatch[1] === "½-½" ? "1/2-1/2" : headerMatch[1];
  }
  const clean = pgn.trim();
  if (clean.endsWith("1-0")) return "1-0";
  if (clean.endsWith("0-1")) return "0-1";
  if (clean.endsWith("1/2-1/2") || clean.endsWith("½-½")) return "1/2-1/2";
  return null;
}

export default function AnalyseGameReviewPage(): React.JSX.Element {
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

  return (
    <NavigationShell>
      <GameReview initial={loaded.initial} meta={loaded.meta} />
    </NavigationShell>
  );
}

function GameReview({ initial, meta }: { initial: GameAnalysisResponse; meta: any }): React.JSX.Element {
  const [useLlm, setUseLlm] = useState<boolean>(meta?.useLlm ?? true);
  const [apiKey, setApiKey] = useState<string>(meta?.apiKey || "");
  const [showSettings, setShowSettings] = useState(false);
  const userProvider: string = meta?.userProvider || "gemini";
  const streamPgn: string | null = meta?.isFast && meta?.pgn ? meta.pgn : null;

  const [multipv, setMultipv] = useState<number>(3);
  const [movetimeMs, setMovetimeMs] = useState<number>(3000);
  const [analysisOn, setAnalysisOn] = useState<boolean>(true);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("mw_engine_settings");
      if (saved) {
        const parsed = JSON.parse(saved);
        const parsedMpv = Math.min(3, Math.max(1, Number(parsed.multipv) || 3));
        setMultipv(parsedMpv);
        const validMs = [1000, 3000, 5000, 10000];
        const parsedMs = validMs.includes(Number(parsed.movetimeMs)) ? Number(parsed.movetimeMs) : 3000;
        setMovetimeMs(parsedMs);
        if (typeof parsed.analysisOn === "boolean") setAnalysisOn(parsed.analysisOn);
      }
    } catch {}
  }, []);

  const { moves, summary, status, scan, explainState, requestExplanation } = useGameAnalysis({
    initial,
    pgn: streamPgn,
    playerLevel: "intermediate",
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

  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");

  const currentAnalysis: MoveAnalysis | null = moves[selectedMoveIndex] || null;
  const aiWaiting = explainState[selectedMoveIndex] === "loading" || (exploreMode && exploreExplain === "loading");

  const { boardPosition, lastMoveSquares, isRepetition, isDraw } = React.useMemo(() => {
    const chess = new Chess();
    let lastMove: { from: string; to: string } | undefined = undefined;

    for (let i = 0; i <= selectedMoveIndex && i < moves.length; i++) {
      const m = moves[i];
      try {
        const res = chess.move(m.move_san);
        if (i === selectedMoveIndex) {
          lastMove = { from: res.from, to: res.to };
        }
      } catch {
        try {
          const res = chess.move({
            from: m.move_uci.slice(0, 2),
            to: m.move_uci.slice(2, 4),
            promotion: m.move_uci.length > 4 ? m.move_uci[4] : undefined,
          });
          if (i === selectedMoveIndex) {
            lastMove = { from: res.from, to: res.to };
          }
        } catch {
          break;
        }
      }
    }

    const hist = chess.history({ verbose: true });
    let rep = false;
    if (hist.length >= 8) {
      const last4 = hist.slice(-4).map((m) => `${m.from}-${m.to}`);
      const prev4 = hist.slice(-8, -4).map((m) => `${m.from}-${m.to}`);
      if (last4.join() === prev4.join()) rep = true;
    }

    return {
      boardPosition: chess.fen(),
      lastMoveSquares: lastMove,
      isRepetition: rep,
      isDraw: chess.isDraw() || rep,
    };
  }, [moves, selectedMoveIndex]);

  const liveFen = exploreMode ? (exploreFen || boardPosition) : boardPosition;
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

  // Best move green arrow
  const bestMoveArrow = React.useMemo(() => {
    let bestArrow: { from: string; to: string } | null = null;

    try {
      const bCurrent = new Chess(liveFen);
      if (bCurrent.isGameOver()) return null;

      const turn = bCurrent.turn();

      // Green Arrow: Best move for current side to move
      if (liveLines && liveLines.length > 0 && liveLines[0]?.pv && liveLines[0].pv.length > 0) {
        const uci = liveLines[0].pv[0];
        if (uci && uci.length >= 4) {
          try {
            const testGame = new Chess(liveFen);
            const m = testGame.move({
              from: uci.slice(0, 2),
              to: uci.slice(2, 4),
              promotion: uci.length > 4 ? (uci[4] as any) : undefined,
            });
            if (m && m.color === turn) {
              bestArrow = { from: m.from, to: m.to };
            }
          } catch {}
        }
      }

      if (!bestArrow && !exploreMode && moves[selectedMoveIndex + 1]?.best_move) {
        try {
          const testGame = new Chess(liveFen);
          const m = testGame.move(moves[selectedMoveIndex + 1].best_move);
          if (m && m.color === turn) {
            bestArrow = { from: m.from, to: m.to };
          }
        } catch {
          const raw = moves[selectedMoveIndex + 1].best_move;
          if (raw && raw.length >= 4) {
            try {
              const testGame = new Chess(liveFen);
              const m = testGame.move({ from: raw.slice(0, 2), to: raw.slice(2, 4) });
              if (m && m.color === turn) bestArrow = { from: m.from, to: m.to };
            } catch {}
          }
        }
      }

      if (!bestArrow && currentAnalysis?.continuation) {
        for (const cand of currentAnalysis.continuation) {
          try {
            const testGame = new Chess(liveFen);
            const m = testGame.move(cand);
            if (m && m.color === turn) {
              bestArrow = { from: m.from, to: m.to };
              break;
            }
          } catch {}
        }
      }
    } catch {}

    return bestArrow;
  }, [liveFen, liveLines, exploreMode, moves, selectedMoveIndex, currentAnalysis]);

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
          const res = await analyzeMove(currentFen, move.san, undefined, false, apiKey || undefined, userProvider, "deep", ctrl.signal,
            { before: toClientPosition(before, stage), after: toClientPosition(after, stage) });
          if (id !== exploreReqRef.current) return;
          setExploreResult(res);
        };
        run(400, 1)
          .then(() => { if (id === exploreReqRef.current) setExploreLoading("deep"); return run(1500, 2); })
          .catch(() => {
            if (id !== exploreReqRef.current) return;
            setExploreLoading("quick");
            return analyzeMove(currentFen, move.san, undefined, false, undefined, userProvider, "quick", ctrl.signal)
              .then((quick) => {
                if (id !== exploreReqRef.current) return;
                setExploreResult(quick);
                setExploreLoading("deep");
                return analyzeMove(currentFen, move.san, undefined, false, apiKey || undefined, userProvider, "deep", ctrl.signal).then((deep) => {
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
    [liveFen, exploreMode, apiKey, userProvider]
  );

  const explainExplored = async () => {
    if (!exploreResult || !exploreBaseFen) return;
    const id = exploreReqRef.current;
    setExploreExplain("loading");
    try {
      const res = await explainMove(exploreResult, exploreBaseFen, apiKey || undefined, userProvider);
      if (id !== exploreReqRef.current) return;
      if (res && res.explanation && res.explanation_source === "llm") {
        setExploreResult((prev) => prev ? { ...prev, explanation: res.explanation, lesson: res.lesson || prev.lesson, explanation_source: "llm" } : prev);
        setExploreExplain("idle");
      } else setExploreExplain("failed");
    } catch {
      if (id === exploreReqRef.current) setExploreExplain("failed");
    }
  };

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

  const goToPrevMove = () => {
    exitExploreMode();
    setSelectedMoveIndex((prev) => Math.max(0, prev - 1));
  };
  const goToNextMove = () => {
    exitExploreMode();
    setSelectedMoveIndex((prev) => Math.min(moves.length - 1, prev + 1));
  };
  const handleSelectMove = (index: number) => {
    exitExploreMode();
    setSelectedMoveIndex(index);
  };
  const toggleOrientation = () => setBoardOrientation((prev) => (prev === "white" ? "black" : "white"));

  const displayedAnalysis = exploreMode ? exploreResult : currentAnalysis;

  return (
    <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 max-w-7xl mx-auto w-full gap-3">
      {/* Top Header Bar matching Screenshot 7 & 8 */}
      <header className="px-3 py-2 flex items-center justify-between border-b border-[#363430] bg-[#1b1a17] rounded-xl shadow-md">
        <div className="flex items-center gap-2">
          <Link
            href="/"
            aria-label="Back to home"
            className="p-1.5 rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors"
            title="Back to home"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
          </Link>
          {exploreMode && (
            <button
              onClick={exitExploreMode}
              title="Return to Game"
              className="px-2 py-1 rounded-md text-xs font-bold bg-[#81b64c]/20 text-[#81b64c] border border-[#81b64c]/40"
            >
              ↩ Return
            </button>
          )}
        </div>

        <h1 className="text-base sm:text-lg font-bold text-white tracking-wide">Analysis</h1>

        <div className="flex items-center gap-1">
          <button
            onClick={toggleOrientation}
            title="Flip board orientation"
            className="p-1.5 rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4" />
            </svg>
          </button>
          <button
            onClick={() => setShowSettings(true)}
            title="Engine Settings"
            className="p-1.5 rounded-lg text-[#a8a6a2] hover:text-white hover:bg-[#262522] transition-colors"
          >
            <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
          </button>
        </div>
      </header>

      {/* Desktop Layout matching Screenshot 7 */}
      <div className="hidden lg:grid grid-cols-12 gap-5 items-start flex-1 min-h-0">
        {/* Left Column: Horizontal EvalBar above Chessboard */}
        <section className="col-span-7 xl:col-span-8 flex flex-col items-center gap-2">
          <div className="w-full max-w-[540px]">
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

          <div className="w-full max-w-[540px] aspect-square rounded-xl overflow-hidden border border-[#363430] shadow-2xl bg-[#262522]">
            <ChessBoard
              position={exploreMode ? (exploreFen || boardPosition) : boardPosition}
              lastMove={exploreMode ? exploreLastMove : lastMoveSquares}
              lastMoveColor={exploreMode ? undefined : LAST_MOVE_TINT[String(currentAnalysis?.classification).toUpperCase()]}
              classification={exploreMode ? undefined : currentAnalysis?.classification}
              badgeSquare={exploreMode ? undefined : lastMoveSquares?.to}
              bestMoveArrow={bestMoveArrow}
              boardOrientation={boardOrientation}
              mode="interactive"
              onPieceDrop={handleExploreMove}
            />
          </div>
        </section>

        {/* Right Column: Coach Card + Engine Lines + MOVES & QUALITY */}
        <section className="col-span-5 xl:col-span-4 flex flex-col gap-3">
          {/* Top Panel: Coach / Recommendation Card */}
          <ExplanationPanel
            analysis={displayedAnalysis}
            onExplain={scanning ? undefined : exploreMode ? explainExplored : () => requestExplanation(selectedMoveIndex)}
            explainState={exploreMode ? (exploreExplain === "idle" ? undefined : exploreExplain) : explainState[selectedMoveIndex]}
            aiWaiting={aiWaiting}
            emptyText={exploreMode ? "Analyzing your move..." : "Select a move to see coaching"}
            fen={liveFen}
            gameResult={gameResult}
            liveMate={liveLines[0]?.mate}
          />

          {/* Middle Panel: Alternative Engine Lines */}
          <AnalysisLines
            fen={liveFen}
            lines={liveLines}
            depth={liveDepth}
            multipv={multipv}
            enabled={analysisOn}
            waiting={scanning}
          />

          {/* Bottom Panel: MOVES & QUALITY Paired Table */}
          <MoveList
            moves={moves}
            selectedMoveIndex={selectedMoveIndex}
            onSelectMove={handleSelectMove}
          />
        </section>
      </div>

      {/* Mobile Layout matching Screenshot 8 */}
      <div className="lg:hidden flex flex-col gap-3 items-center flex-1 min-h-0 w-full max-w-[540px] mx-auto">
        {/* 1. Engine Lines Card */}
        <div className="w-full">
          <AnalysisLines
            fen={liveFen}
            lines={liveLines}
            depth={liveDepth}
            multipv={multipv}
            enabled={analysisOn}
            waiting={scanning}
          />
        </div>

        {/* 2. Coach / Recommendation Card */}
        <div className="w-full">
          <ExplanationPanel
            analysis={displayedAnalysis}
            onExplain={scanning ? undefined : exploreMode ? explainExplored : () => requestExplanation(selectedMoveIndex)}
            explainState={exploreMode ? (exploreExplain === "idle" ? undefined : exploreExplain) : explainState[selectedMoveIndex]}
            aiWaiting={aiWaiting}
            emptyText={exploreMode ? "Analyzing your move..." : "Select a move to see coaching"}
            fen={liveFen}
            gameResult={gameResult}
            liveMate={liveLines[0]?.mate}
          />
        </div>

        {/* 3. Horizontal EvalBar directly above board */}
        <div className="w-full">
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

        {/* 4. Chessboard */}
        <div className="w-full aspect-square rounded-xl overflow-hidden border border-[#363430] shadow-2xl bg-[#262522]">
          <ChessBoard
            position={exploreMode ? (exploreFen || boardPosition) : boardPosition}
            lastMove={exploreMode ? exploreLastMove : lastMoveSquares}
            lastMoveColor={exploreMode ? undefined : LAST_MOVE_TINT[String(currentAnalysis?.classification).toUpperCase()]}
            classification={exploreMode ? undefined : currentAnalysis?.classification}
            badgeSquare={exploreMode ? undefined : lastMoveSquares?.to}
            bestMoveArrow={bestMoveArrow}
            boardOrientation={boardOrientation}
            mode="interactive"
            onPieceDrop={handleExploreMove}
          />
        </div>

        {/* 5. Move Navigation Strip with < and > */}
        <div className="w-full h-11">
          <MoveStrip
            moves={moves}
            selectedMoveIndex={selectedMoveIndex}
            onSelectMove={handleSelectMove}
            onPrev={goToPrevMove}
            onNext={goToNextMove}
            canPrev={selectedMoveIndex > 0}
            canNext={selectedMoveIndex < moves.length - 1}
          />
        </div>
      </div>

      <SettingsSheet
        open={showSettings}
        onClose={() => setShowSettings(false)}
        useLlm={useLlm}
        onToggleLlm={setUseLlm}
        multipv={multipv}
        onMultipvChange={(n) => {
          setMultipv(n);
          try {
            const saved = JSON.parse(localStorage.getItem("mw_engine_settings") || "{}");
            localStorage.setItem("mw_engine_settings", JSON.stringify({ ...saved, multipv: n }));
          } catch {}
        }}
        movetimeMs={movetimeMs}
        onMovetimeChange={(ms) => {
          setMovetimeMs(ms);
          try {
            const saved = JSON.parse(localStorage.getItem("mw_engine_settings") || "{}");
            localStorage.setItem("mw_engine_settings", JSON.stringify({ ...saved, movetimeMs: ms }));
          } catch {}
        }}
        analysisOn={analysisOn}
        onAnalysisOnChange={(v) => {
          setAnalysisOn(v);
          try {
            const saved = JSON.parse(localStorage.getItem("mw_engine_settings") || "{}");
            localStorage.setItem("mw_engine_settings", JSON.stringify({ ...saved, analysisOn: v }));
          } catch {}
        }}
      />
    </div>
  );
}
