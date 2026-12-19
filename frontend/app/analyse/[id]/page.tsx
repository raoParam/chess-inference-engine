"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import ChessBoard from "@/components/ChessBoard";
import { AnalysisWorkspace, AnalysisPlayerRow } from "@/components/AnalysisWorkspace";
import MoveTree, { type MoveTreeNode } from "@/components/MoveTree";
import MoveStrip from "@/components/MoveStrip";
import ExplanationPanel from "@/components/ExplanationPanel";
import EvalBar from "@/components/EvalBar";
import SettingsSheet from "@/components/SettingsSheet";
import AnalysisLines from "@/components/AnalysisLines";
import NavigationShell from "@/components/NavigationShell";
import { GameAnalysisResponse, getChessComGame, type MoveAnalysis } from "@/lib/api";
import { readAnalysisPlayers } from "@/lib/analysisPlayers";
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

const EMPTY_ANALYSIS: GameAnalysisResponse = {
  game_id: "",
  moves: [],
  summary: { total_blunders: 0, total_mistakes: 0, total_inaccuracies: 0, key_moments: [], recurring_weaknesses: [] },
};

export default function AnalyseGameReviewPage(): React.JSX.Element {
  const { id } = useParams<{ id: string }>();
  const [loaded, setLoaded] = useState<{ initial: GameAnalysisResponse; meta: any } | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoaded(null);
      setLoadError(null);
      try {
        const stored = JSON.parse(sessionStorage.getItem("analysis_meta") || "null");
        const matches = stored?.gameId === id || stored?.chessComGameUuid === id ||
          (id.startsWith("pgn-") && stored?.pgn && !stored?.gameId && !stored?.chessComGameUuid);
        let meta = matches ? stored : null;
        let initial = EMPTY_ANALYSIS;
        if (!meta && !id.startsWith("pgn-")) {
          const game = await getChessComGame(id);
          if (!game.pgn) throw new Error("Game moves are unavailable.");
          meta = { pgn: game.pgn, gameId: id, chessComGameUuid: id, isFast: true, white: game.white, black: game.black, endTime: game.end_time };
        }
        if (!meta?.pgn) throw new Error("Open a game from your library or import a PGN.");
        if (matches && !meta.isFast && !meta.chessComGameUuid) {
          const saved = JSON.parse(sessionStorage.getItem("current_game_analysis") || "null");
          if (saved?.moves?.length) initial = saved;
          else meta = { ...meta, isFast: true };
        }
        if (cancelled) return;
        setLoaded({ initial, meta });
      } catch (error) {
        if (!cancelled) setLoadError(error instanceof Error ? error.message : "Could not load the game.");
      }
    }
    void load();
    return () => { cancelled = true; };
  }, [id]);

  return (
    <NavigationShell>
      {loaded ? <GameReview key={id} initial={loaded.initial} meta={loaded.meta} /> :
        <div className="mx-auto max-w-lg p-8 text-center text-sm text-[#bcbcbc]" role="status">
          {loadError || "Loading game…"}
          {loadError && <Link href="/" className="block mt-4 font-semibold text-[#a5ce76]">Back to game library</Link>}
        </div>}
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
    onStep: step => navigateVariation(step),
    onToggleOrientation: toggleOrientation,
  });

  // Interactive explore mode hook
  const {
    exploreMode,
    exploreResult,
    exploreLastMove,
    exploreLoading,
    exploreExplain,
    liveFen,
    exitExploreMode,
    handleExploreMove,
    explainExplored,
    variations,
    activeVariation,
    variationLine,
    selectVariation,
    navigateVariation,
  } = useExploreMode({
    boardPosition,
    selectedMoveIndex,
    mainline: moves,
    apiKey: apiKey || undefined,
    userProvider,
  });

  const mainFens = useMemo(() => {
    try { return meta?.pgn ? parsePgn(meta.pgn).fens : []; } catch { return []; }
  }, [meta?.pgn]);
  const treeNodes: MoveTreeNode[] = [
    ...moves.map((move, index) => ({
      id: `main:${index}`, parentId: index ? `main:${index - 1}` : null,
      san: move.move_san, beforeFen: mainFens[index], classification: move.classification, status: move.classificationStatus,
    })),
    ...variations.map(node => ({
      id: node.id, parentId: node.parentId, san: node.san, beforeFen: node.beforeFen,
      classification: node.result?.classification, status: node.status,
    })),
  ];
  const selectedTreeId = activeVariation?.id || (selectedMoveIndex >= 0 ? `main:${selectedMoveIndex}` : null);
  const selectTreeNode = (id: string | null) => {
    if (!id || id.startsWith("main:")) {
      handleSelectMove(id ? Number(id.slice(5)) : -1);
      return;
    }
    const node = variations.find(item => item.id === id);
    if (!node) return;
    handleSelectMove(node.rootIndex);
    selectVariation(id);
  };
  const prefixLength = activeVariation ? activeVariation.rootIndex + 1 : moves.length;
  const stripMoves = activeVariation ? [
    ...moves.slice(0, prefixLength),
    ...variationLine.map(node => node.result || ({
      move_san: node.san, move_uci: node.uci, classification: "", classificationStatus: node.status,
    } as MoveAnalysis)),
  ] : moves;
  const stripIndex = activeVariation
    ? prefixLength + variationLine.findIndex(node => node.id === activeVariation.id)
    : selectedMoveIndex;

  useEffect(() => {
    if (status !== "done" || waitingForClassification) return;
    try {
      sessionStorage.setItem("current_game_analysis", JSON.stringify({ game_id: initial.game_id, moves, summary }));
      sessionStorage.setItem("analysis_meta", JSON.stringify({ ...meta, isFast: false }));
    } catch {}
  }, [status, waitingForClassification, initial.game_id, moves, summary, meta]);

  const playerData = useMemo(() => readAnalysisPlayers(meta || {}), [meta]);
  const clocks: { white?: string; black?: string } = exploreMode ? {} : playerData.clocks[selectedMoveIndex + 1] || {};
  const whitePlayer = { ...playerData.white, clock: clocks.white };
  const blackPlayer = { ...playerData.black, clock: clocks.black };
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
  const liveLine = liveLines[0];
  const displayedEval = displayedAnalysis?.eval_after ?? (liveLine
    ? liveLine.mate ? Math.sign(liveLine.mate) * (999 - Math.abs(liveLine.mate)) : (liveLine.cp ?? 0) / 100
    : undefined);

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
      <header className="analysis-header">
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

        <h1 className="text-base sm:text-lg font-bold text-white tracking-wide">
          Analysis
          {playerData.timestamp && <span className="block text-xs font-normal text-[#aaa] tracking-normal">{playerData.timestamp}</span>}
        </h1>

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

      <AnalysisWorkspace
        board={<>
          <div className="w-full max-w-[540px]">
            <EvalBar
              orientation="horizontal"
              boardOrientation={boardOrientation}
              evalBefore={exploreMode && !exploreResult ? currentAnalysis?.eval_after : displayedAnalysis?.eval_before}
              evalAfter={displayedEval}
              classification={displayedAnalysis?.classification}
              pending={classificationPending}
              fen={liveFen}
              liveMate={liveLines[0]?.mate}
              continuation={displayedAnalysis?.continuation}
            />
          </div>

          <AnalysisPlayerRow color={boardOrientation === "white" ? "black" : "white"} player={boardOrientation === "white" ? blackPlayer : whitePlayer} />
          <div className="w-full max-w-[540px]">
            <ChessBoard
              id="review-board"
              position={liveFen}
              gameResult={gameResult}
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
              onPieceDrop={(from, to, promotion) => {
                const next = moves[selectedMoveIndex + 1]?.move_uci;
                if (!exploreMode && next && (next === from + to || next === from + to + promotion)) {
                  handleSelectMove(selectedMoveIndex + 1);
                  return true;
                }
                return handleExploreMove(from, to, promotion);
              }}
            />
          </div>

          <AnalysisPlayerRow color={boardOrientation} player={boardOrientation === "white" ? whitePlayer : blackPlayer} />
          {/* Move navigation */}
          <div className="w-full max-w-[540px] h-11">
            <MoveStrip
              moves={stripMoves}
              selectedMoveIndex={stripIndex}
              onSelectMove={index => activeVariation && index >= prefixLength ? selectTreeNode(variationLine[index - prefixLength]?.id || null) : handleSelectMove(index)}
              onPrev={goToPrevMove}
              onNext={goToNextMove}
              canPrev={stripIndex >= 0}
              canNext={stripIndex < stripMoves.length - 1}
            />
          </div>
        </>}
        tools={<>
          <div className="order-2 w-full">
            <AnalysisLines
              fen={liveFen}
              lines={liveLines}
              depth={liveDepth}
              multipv={multipv}
              enabled={analysisOn}
              waiting={scanning}
            />
          </div>

          <div className="order-1 w-full">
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
              liveMate={liveLines[0]?.mate}
            />
          </div>

          <div className="order-3 w-full">
            <MoveTree nodes={treeNodes} activeId={selectedTreeId} onSelect={selectTreeNode} />
          </div>
        </>}
      />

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
