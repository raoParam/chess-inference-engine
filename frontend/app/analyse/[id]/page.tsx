"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import ChessBoard from "@/components/ChessBoard";
import MoveList from "@/components/MoveList";
import MoveStrip from "@/components/MoveStrip";
import ExplanationPanel from "@/components/ExplanationPanel";
import EvalBar from "@/components/EvalBar";
import SettingsSheet from "@/components/SettingsSheet";
import AnalysisLines from "@/components/AnalysisLines";
import NavigationShell from "@/components/NavigationShell";
import { GameAnalysisResponse, type MoveAnalysis } from "@/lib/api";
import { parsePgn } from "@/lib/engine/gameAnalysis";
import { useGameAnalysis } from "@/lib/useGameAnalysis";
import { useLiveAnalysis } from "@/lib/useLiveAnalysis";
import { LAST_MOVE_TINT } from "@/lib/constants/chessTokens";
import { useEngineSettings } from "@/lib/hooks/useEngineSettings";
import { useReviewNavigation } from "@/lib/hooks/useReviewNavigation";
import { useExploreMode } from "@/lib/hooks/useExploreMode";
import { useBestMoveArrow } from "@/lib/hooks/useBestMoveArrow";
import { useChessComGameAnalysis } from "@/lib/useChessComGameAnalysis";
import AnalysisProgressModal from "@/components/AnalysisProgressModal";
import { useMoveExplanation } from "@/lib/useMoveExplanation";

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
  const apiKey: string = meta?.apiKey || "";
  const userProvider: string = meta?.userProvider || "gemini";
  const streamPgn: string | null = meta?.isFast && meta?.pgn ? meta.pgn : null;
  const chessComGameUuid: string | null = meta?.chessComGameUuid || null;

  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");
  const toggleOrientation = () => setBoardOrientation((prev) => (prev === "white" ? "black" : "white"));

  // Centralized engine settings
  const {
    multipv,
    setMultipv,
    movetimeMs,
    setMovetimeMs,
    analysisOn,
    setAnalysisOn,
    showSettings,
    setShowSettings,
    useLlm,
    setUseLlm,
  } = useEngineSettings(meta?.useLlm ?? true);

  const chessComAnalysis = useChessComGameAnalysis(
    chessComGameUuid,
    chessComGameUuid ? meta?.pgn || null : null,
    {
      multipv,
      movetimeMs,
      useLlm,
    }
  );

  useEffect(() => {
    if (chessComGameUuid && meta?.pgn) {
      void chessComAnalysis.run(false);
    }
  }, [chessComGameUuid, meta?.pgn]);

  // Background game analysis
  const gameHook = useGameAnalysis({
    initial,
    pgn: chessComGameUuid ? null : streamPgn,
    playerLevel: "intermediate",
    useLlm,
    apiKey: apiKey || undefined,
    userProvider,
    engineMode: "browser",
  });

  const waitingForClassification = chessComGameUuid
    ? !chessComAnalysis.analysis
    : Boolean(streamPgn && gameHook.status !== "done");
  const classificationFailed = chessComGameUuid
    ? chessComAnalysis.progress.stage === "failed"
    : gameHook.status === "error";
  const pendingMoves = useMemo<MoveAnalysis[]>(() => {
    if (!meta?.pgn) return [];
    try {
      const parsed = parsePgn(meta.pgn);
      return parsed.sans.map((san, i) => ({
        move_san: san,
        move_uci: parsed.ucis[i],
        classification: "",
        classificationStatus: classificationFailed ? "failed" : "pending",
        eval_before: 0, eval_after: 0, eval_delta: 0,
        best_move: "", best_move_explanation: "", continuation: [],
        position_delta: {} as MoveAnalysis["position_delta"],
        concepts_matched: [], reasoning_chain: [], explanation: "", lesson: "", explanation_source: "",
      }));
    } catch { return []; }
  }, [meta?.pgn, classificationFailed]);
  const baseMoves = waitingForClassification ? pendingMoves : (chessComAnalysis.analysis?.moves || gameHook.moves);
  const summary = chessComAnalysis.analysis?.summary || gameHook.summary;
  const status = chessComAnalysis.analysis ? "done" : gameHook.status;
  const scan = chessComGameUuid ? chessComAnalysis.progress.positionProgress || null : gameHook.scan;
  const moveExplanation = useMoveExplanation({
    pgn: meta?.pgn || null,
    moves: baseMoves,
    evidence: chessComAnalysis.evidence,
    gameUuid: chessComGameUuid,
    apiKey,
    userProvider,
  });
  const moves = moveExplanation.moves;

  // Review navigation hook
  const {
    selectedMoveIndex,
    currentAnalysis,
    boardPosition,
    lastMoveSquares,
    computeGameResult,
    goToPrevMove,
    goToNextMove,
    handleSelectMove,
  } = useReviewNavigation({
    moves,
    pgn: meta?.pgn,
    onBeforeNavigate: () => exitExploreMode(),
    onToggleOrientation: toggleOrientation,
  });

  // Interactive explore mode hook
  const {
    exploreMode,
    exploreFen,
    exploreResult,
    exploreLastMove,
    exploreLoading,
    exploreExplain,
    liveFen,
    exitExploreMode,
    handleExploreMove,
    explainExplored,
  } = useExploreMode({
    boardPosition,
    apiKey: apiKey || undefined,
    userProvider,
  });

  useEffect(() => {
    if (status !== "done" || waitingForClassification) return;
    try {
      sessionStorage.setItem("current_game_analysis", JSON.stringify({ game_id: initial.game_id, moves, summary }));
      sessionStorage.setItem("analysis_meta", JSON.stringify({ ...meta, isFast: false }));
    } catch {}
  }, [status, waitingForClassification, initial.game_id, moves, summary, meta]);

  const gameResult = computeGameResult(liveFen, exploreMode);
  const scanning = waitingForClassification && !classificationFailed || status === "streaming" || scan !== null;

  const { lines: liveLines, depth: liveDepth } = useLiveAnalysis(liveFen, {
    enabled: analysisOn && !scanning,
    multipv,
    movetimeMs,
  });

  const bestMoveArrow = useBestMoveArrow(
    liveFen,
    liveLines,
    exploreMode,
    moves,
    selectedMoveIndex
  );

  const aiWaiting =
    moveExplanation.states[selectedMoveIndex] === "loading" ||
    (exploreMode && exploreExplain === "loading");
  const displayedAnalysis = exploreMode ? exploreResult : waitingForClassification ? null : currentAnalysis;
  const classificationPending = exploreMode ? exploreLoading !== null : waitingForClassification && !classificationFailed;

  const chessComProgress = chessComAnalysis.progress;
  const chessComRunning = chessComGameUuid && !["idle", "complete", "failed"].includes(chessComProgress.stage);
  const chessComPercentage = chessComProgress.percentage ?? (
    chessComProgress.stage === "loading" ? 5 :
    chessComProgress.stage === "validating" ? 10 :
    chessComProgress.stage === "initializing" ? 15 :
    chessComProgress.stage === "coaching" ? 85 :
    chessComProgress.stage === "saving" ? 95 : 0
  );

  return (
    <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 max-w-7xl mx-auto w-full gap-3">
      {chessComRunning && (
        <AnalysisProgressModal
          status={chessComProgress.status}
          progress={chessComPercentage}
        />
      )}
      {/* Top Header Bar */}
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
          {chessComGameUuid && (
            <button
              type="button"
              onClick={() => { void chessComAnalysis.run(true); }}
              disabled={chessComAnalysis.progress.stage === "analyzing" || chessComAnalysis.progress.stage === "coaching" || chessComAnalysis.progress.stage === "saving"}
              className="px-2.5 py-1.5 rounded-lg text-xs font-bold text-[#d1cec7] hover:text-white hover:bg-[#262522] border border-[#363430] disabled:opacity-50"
            >
              Re-analyze
            </button>
          )}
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

      {/* Unified Responsive Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start flex-1 min-h-0 w-full max-w-[540px] lg:max-w-none mx-auto">
        {/* Left Column on Desktop / Bottom Block on Mobile: EvalBar + Chessboard + MoveStrip */}
        <section className="order-1 col-span-1 lg:col-span-7 xl:col-span-8 flex flex-col items-center gap-2 w-full">
          <div className="w-full max-w-[540px]">
            <EvalBar
              orientation="horizontal"
              boardOrientation={boardOrientation}
              evalBefore={exploreMode && !exploreResult ? currentAnalysis?.eval_after : displayedAnalysis?.eval_before}
              evalAfter={exploreMode && !exploreResult ? currentAnalysis?.eval_after : displayedAnalysis?.eval_after}
              classification={displayedAnalysis?.classification}
              pending={classificationPending}
              fen={liveFen}
              gameResult={gameResult}
              liveMate={liveLines[0]?.mate}
              continuation={displayedAnalysis?.continuation}
            />
          </div>

          <div className="w-full max-w-[540px]">
            <ChessBoard
              id="review-board"
              position={liveFen}
              lastMove={exploreMode ? exploreLastMove : lastMoveSquares}
              lastMoveColor={displayedAnalysis?.classification ? LAST_MOVE_TINT[displayedAnalysis.classification.toUpperCase()] : undefined}
              classification={displayedAnalysis?.classification}
              isAnalyzing={classificationPending}
              analyzingSquare={exploreMode ? exploreLastMove?.to : lastMoveSquares?.to}
              badgeSquare={
                exploreMode
                  ? exploreLastMove?.to
                  : (lastMoveSquares?.to || currentAnalysis?.position_delta?.to_square || (currentAnalysis?.move_uci && currentAnalysis.move_uci.length >= 4 ? currentAnalysis.move_uci.slice(2, 4) : undefined))
              }
              bestMoveArrow={analysisOn ? bestMoveArrow : null}
              boardOrientation={boardOrientation}
              mode="interactive"
              onPieceDrop={handleExploreMove}
            />
          </div>

          {/* MoveStrip for mobile viewports */}
          <div className="w-full max-w-[540px] h-11 lg:hidden">
            <MoveStrip
              moves={moves}
              selectedMoveIndex={selectedMoveIndex}
              onSelectMove={handleSelectMove}
              onPrev={goToPrevMove}
              onNext={goToNextMove}
              canPrev={selectedMoveIndex >= 0}
              canNext={selectedMoveIndex < moves.length - 1}
            />
          </div>
        </section>

        {/* Right Column on Desktop / Top Block on Mobile: AnalysisLines + ExplanationPanel + MoveList */}
        <section className="order-2 col-span-1 lg:col-span-5 xl:col-span-4 flex flex-col gap-3 w-full">
          <div className="order-1 lg:order-2 w-full">
            <AnalysisLines
              fen={liveFen}
              lines={liveLines}
              depth={liveDepth}
              multipv={multipv}
              enabled={analysisOn}
              waiting={scanning}
            />
          </div>

          <div className="order-2 lg:order-1 w-full">
            <ExplanationPanel
              analysis={displayedAnalysis}
              onExplain={
                scanning || classificationFailed || classificationPending
                  ? undefined
                  : exploreMode
                    ? explainExplored
                    : () => { void moveExplanation.requestExplanation(selectedMoveIndex); }
              }
              explainState={
                exploreMode
                  ? (exploreExplain === "idle" ? undefined : exploreExplain)
                  : (moveExplanation.states[selectedMoveIndex] === "idle"
                      ? undefined
                      : moveExplanation.states[selectedMoveIndex])
              }
              aiWaiting={aiWaiting}
              errorMessage={moveExplanation.errors[selectedMoveIndex]}
              emptyText={classificationFailed ? "Analysis failed. Retry analysis to continue." : classificationPending ? "Analyzing move…" : exploreMode ? "Move analysis unavailable" : "Select a move to see coaching"}
              fen={liveFen}
              gameResult={gameResult}
              liveMate={liveLines[0]?.mate}
            />
          </div>

          <div className="order-3 hidden lg:block w-full">
            <MoveList
              moves={moves}
              selectedMoveIndex={selectedMoveIndex}
              onSelectMove={handleSelectMove}
            />
          </div>
        </section>
      </div>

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
