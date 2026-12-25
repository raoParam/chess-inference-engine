"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { DEFAULT_POSITION } from "chess.js";
import ChessBoard from "@/components/ChessBoard";
import { AnalysisHeader, AnalysisWorkspace, AnalysisPlayerRow, MoveNavigation } from "@/components/AnalysisWorkspace";
import MoveTree, { type MoveTreeNode } from "@/components/MoveTree";
import GameReviewCard from "@/components/GameReviewCard";
import { readFavouriteGames } from "@/lib/favouriteGames";
import { getBotGameById } from "@/lib/bots/botStorage";
import ExplanationPanel from "@/components/ExplanationPanel";
import EvalBar from "@/components/EvalBar";
import SettingsSheet from "@/components/SettingsSheet";
import AnalysisLines from "@/components/AnalysisLines";
import NavigationShell, { useAnalysisFocus } from "@/components/NavigationShell";
import { GameAnalysisResponse, getChessComGame, type MoveAnalysis } from "@/lib/api";
import { getFallbackAvatarUrl } from "@/lib/avatars";
import { readAnalysisPlayers } from "@/lib/analysisPlayers";
import { parsePgn } from "@/lib/engine/gameAnalysis";
import { useGameAnalysis } from "@/lib/useGameAnalysis";
import { useLiveAnalysis } from "@/lib/useLiveAnalysis";
import { LAST_MOVE_TINT } from "@/lib/constants/chessTokens";
import { useEngineSettings } from "@/lib/hooks/useEngineSettings";
import { useOpeningName } from "@/lib/hooks/useOpeningName";
import { useReviewNavigation } from "@/lib/hooks/useReviewNavigation";
import { useExploreMode } from "@/lib/hooks/useExploreMode";
import { useBestMoveArrow } from "@/lib/hooks/useBestMoveArrow";
import { useChessComGameAnalysis } from "@/lib/useChessComGameAnalysis";
import AnalysisProgressModal from "@/components/AnalysisProgressModal";
import ShareGameModal from "@/components/ShareGameModal";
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
        const favourite = readFavouriteGames().find(game => game.id === id);
        if (!meta && favourite) {
          meta = { ...favourite, gameId: id, isFast: true };
        }
        if (!meta && id.startsWith("bot-")) {
          const botGame = getBotGameById(id);
          if (botGame) {
            const whiteIsPlayer = botGame.playerColor === "white";
            const playerAvatar = getFallbackAvatarUrl(botGame.playerUsername || botGame.playerName);
            meta = {
              pgn: botGame.pgn,
              gameId: id,
              chessComGameUuid: id,
              isBotGame: true,
              useLlm: true,
              userProvider: "gemini",
              isFast: true,
              white: {
                username: whiteIsPlayer ? botGame.playerName : `${botGame.botName} (Bot)`,
                rating: whiteIsPlayer ? (botGame.playerRating ?? undefined) : botGame.botRating,
                avatar: whiteIsPlayer ? playerAvatar : `/bots/${botGame.botName}.png`,
              },
              black: {
                username: whiteIsPlayer ? `${botGame.botName} (Bot)` : botGame.playerName,
                rating: whiteIsPlayer ? botGame.botRating : (botGame.playerRating ?? undefined),
                avatar: whiteIsPlayer ? `/bots/${botGame.botName}.png` : playerAvatar,
              },
            };
          }
        }
        if (!meta && !id.startsWith("pgn-") && !id.startsWith("bot-")) {
          const game = await getChessComGame(id);
          if (!game.pgn) throw new Error("Game moves are unavailable.");
          meta = {
            pgn: game.pgn, gameId: id, chessComGameUuid: id, isFast: true,
            white: game.white, black: game.black, openingName: game.opening_name, openingEco: game.eco,
          };
        }
        if (!meta?.pgn) throw new Error("Open a game from your library or import a PGN.");
        if (matches && !meta.isFast && !meta.chessComGameUuid) {
          const saved = JSON.parse(sessionStorage.getItem("current_game_analysis") || "null");
          if (saved?.moves?.length) initial = saved;
          else meta = { ...meta, isFast: true };
        }
        if (cancelled) return;
        setLoaded({ initial, meta: { ...meta, gameId: id } });
      } catch (error) {
        if (!cancelled) setLoadError(error instanceof Error ? error.message : "Could not load the game.");
      }
    }
    void load();
    return () => { cancelled = true; };
  }, [id]);

  return (
    <NavigationShell>
      {loaded ? <GameReview key={id} initial={loaded.initial} meta={loaded.meta} /> : loadError ?
        <div className="mx-auto max-w-lg p-8 text-center text-sm text-[#bcbcbc]" role="alert">
          {loadError}
          <Link href="/" className="inline-flex min-h-[44px] items-center justify-center mt-4 px-4 font-semibold text-[#a5ce76] hover:underline">Back to game library</Link>
        </div> : <AnalysisProgressModal status="Loading game…" />}
    </NavigationShell>
  );
}

function GameReview({ initial, meta }: { initial: GameAnalysisResponse; meta: any }): React.JSX.Element {
  const apiKey: string = meta?.apiKey || "";
  const userProvider: string = meta?.userProvider || "gemini";
  const [analysisRevision, setAnalysisRevision] = useState(0);
  const [analysisStarted, setAnalysisStarted] = useState(false);
  const { focused, toggleFocus } = useAnalysisFocus();
  const analysisActive = analysisStarted || focused;
  const streamPgn: string | null = (meta?.isFast || analysisRevision > 0) && meta?.pgn ? meta.pgn : null;
  const chessComGameUuid: string | null = meta?.chessComGameUuid || null;

  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");
  const [shareOpen, setShareOpen] = useState(false);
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
    evalPlacement,
    setEvalPlacement,
    loaderAnimation,
    setLoaderAnimation,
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
    analysisRevision,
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
    evidence: chessComGameUuid ? chessComAnalysis.evidence : gameHook.evidence,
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
    enabled: analysisActive && !waitingForClassification && !classificationFailed,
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
    debugExplored,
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

  const parsedGame = useMemo(() => {
    try { return meta?.pgn ? parsePgn(meta.pgn) : null; } catch { return null; }
  }, [meta?.pgn]);
  const mainFens = parsedGame?.fens || [];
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
  const knownOpening = playerData.opening.name || summary.opening_name;
  const bookOpening = useOpeningName(parsedGame?.ucis || [], !knownOpening && parsedGame?.fens[0] === DEFAULT_POSITION);
  const gameOpening = {
    name: knownOpening || bookOpening?.name,
    eco: playerData.opening.eco || summary.opening_eco || bookOpening?.eco,
  };
  const openingMoves = useMemo(() => [
    ...(parsedGame?.ucis.slice(0, selectedMoveIndex + 1) || []),
    ...(activeVariation ? variationLine.map(node => node.uci) : []),
  ], [parsedGame, selectedMoveIndex, activeVariation, variationLine]);
  const positionOpening = useOpeningName(openingMoves, parsedGame?.fens[0] === DEFAULT_POSITION);
  const opening = analysisActive ? positionOpening || (!exploreMode ? gameOpening : undefined) : gameOpening;
  const clocks: { white?: string; black?: string } = exploreMode ? {} : playerData.clocks[selectedMoveIndex + 1] || {};
  const whitePlayer = { ...playerData.white, clock: clocks.white, avatar: meta?.white?.avatar };
  const blackPlayer = { ...playerData.black, clock: clocks.black, avatar: meta?.black?.avatar };
  const gameResult = computeGameResult(liveFen, exploreMode);
  const chessComProgress = chessComAnalysis.progress;
  const chessComRunning = Boolean(chessComGameUuid && !["idle", "complete", "failed"].includes(chessComProgress.stage));
  const scanning = !classificationFailed && (waitingForClassification || chessComRunning || status === "streaming" || scan !== null);

  const { lines: liveLines, depth: liveDepth } = useLiveAnalysis(liveFen, {
    enabled: analysisOn && analysisActive && !scanning && !classificationFailed,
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
  const displayedEval = liveLine
    ? liveLine.mate ? Math.sign(liveLine.mate) * (999 - Math.abs(liveLine.mate)) : (liveLine.cp ?? 0) / 100
    : displayedAnalysis?.eval_after;

  const scanPercentage = scan
    ? Math.round((scan.phase === 1 ? 10 : 70) + (scan.phase === 1 ? 60 : 25) * scan.done / Math.max(1, scan.total))
    : undefined;
  const chessComPercentage = scanPercentage ?? (
    chessComProgress.stage === "loading" ? 5 :
    chessComProgress.stage === "validating" ? 10 :
    chessComProgress.stage === "initializing" ? 15 :
    chessComProgress.stage === "coaching" ? 85 :
    chessComProgress.stage === "saving" ? 95 : 0
  );
  const retryAnalysis = () => {
    if (focused) toggleFocus();
    setAnalysisStarted(false);
    if (chessComGameUuid) void chessComAnalysis.run(true);
    else setAnalysisRevision(revision => revision + 1);
  };

  if (scanning) {
    return <AnalysisProgressModal
      status={chessComGameUuid ? chessComProgress.status || "Preparing game analysis…" :
        scan ? (scan.phase === 1 ? "Stockfish is evaluating positions…" : "Reviewing critical moves…") : "Preparing game analysis…"}
      progress={chessComGameUuid ? chessComPercentage : scanPercentage}
    />;
  }

  if (classificationFailed) {
    return (
      <div className="flex-1 p-4 max-w-lg w-full mx-auto space-y-4">
        <AnalysisHeader title="Game review" showControls={false} />
        <div className="rounded-xl border border-[#484541] bg-[#262522] p-5 text-center space-y-3" role="alert">
          <p className="text-sm text-[#e0deda]">{chessComAnalysis.error || "Game analysis failed. Please try again."}</p>
          <button type="button" onClick={retryAnalysis} className="w-full min-h-[44px] rounded-xl bg-[#81b64c] hover:bg-[#72a342] text-[#1d2817] font-extrabold text-sm px-4 py-2.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]">Retry analysis</button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 lg:px-4 lg:py-2 max-w-7xl lg:max-w-[1440px] mx-auto w-full gap-3 lg:gap-2">
      <AnalysisHeader showControls={analysisActive}
        onShare={meta?.pgn && moves.length ? () => setShareOpen(true) : undefined}
        onSettings={() => setShowSettings(true)} onFlipBoard={toggleOrientation} />

      <AnalysisWorkspace
        review={{ started: analysisStarted, onChange: setAnalysisStarted }}
        evalPlacement={evalPlacement}
        report={<GameReviewCard moves={moves} fens={mainFens} white={whitePlayer} black={blackPlayer}
          onShare={meta?.pgn && moves.length ? () => setShareOpen(true) : undefined}
          favourite={{
            id: meta.gameId || chessComGameUuid, pgn: meta.pgn,
            white: { username: whitePlayer.name, rating: whitePlayer.rating },
            black: { username: blackPlayer.name, rating: blackPlayer.rating },
            chessComGameUuid: chessComGameUuid || undefined, savedAt: 0,
          }} />}
        coach={<ExplanationPanel
          analysis={displayedAnalysis}
          onDebug={exploreMode ? debugExplored : () => moveExplanation.requestDebug(selectedMoveIndex)}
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
              : (moveExplanation.states[selectedMoveIndex] === "idle" ? undefined : moveExplanation.states[selectedMoveIndex])
          }
          aiWaiting={aiWaiting}
          errorMessage={moveExplanation.errors[selectedMoveIndex]}
          emptyText={classificationFailed ? "Analysis failed. Retry analysis to continue." : classificationPending ? "Analyzing moves…" : exploreMode ? "Move analysis unavailable" : `Game review ready. ${summary.total_blunders} blunders, ${summary.total_mistakes} mistakes and ${summary.total_inaccuracies} inaccuracies. Select a move for coaching.`}
          fen={liveFen}
          liveMate={liveLines[0]?.mate}
        />}
        board={<>
          <AnalysisPlayerRow color={boardOrientation === "white" ? "black" : "white"} player={boardOrientation === "white" ? blackPlayer : whitePlayer} />
          <div className="analysis-eval-top">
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

          <div className="analysis-board-row w-full flex items-stretch gap-2">
            <div className="analysis-eval-side shrink-0">
              <EvalBar
                orientation="vertical"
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
            <div className="flex-1 min-w-0">
              <ChessBoard
                id="review-board"
                position={liveFen}
                gameResult={gameResult}
                lastMove={exploreMode ? exploreLastMove : lastMoveSquares}
                lastMoveColor={displayedAnalysis?.classification ? LAST_MOVE_TINT[displayedAnalysis.classification.toUpperCase()] : undefined}
                classification={displayedAnalysis?.classification}
                isAnalyzing={classificationPending}
                analyzingSquare={exploreMode ? exploreLastMove?.to : lastMoveSquares?.to}
                loaderAnimation={loaderAnimation}
                badgeSquare={
                  exploreMode
                    ? exploreLastMove?.to
                    : (lastMoveSquares?.to || currentAnalysis?.position_delta?.to_square || (currentAnalysis?.move_uci && currentAnalysis.move_uci.length >= 4 ? currentAnalysis.move_uci.slice(2, 4) : undefined))
                }
                bestMoveArrow={analysisOn && analysisActive ? bestMoveArrow : null}
                boardOrientation={boardOrientation}
                mode={analysisActive ? "interactive" : "review"}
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
          </div>

          <AnalysisPlayerRow color={boardOrientation} player={boardOrientation === "white" ? whitePlayer : blackPlayer} />
          {analysisActive && <MoveNavigation
              onPrev={goToPrevMove}
              onNext={goToNextMove}
              canPrev={stripIndex >= 0}
              canNext={stripIndex < stripMoves.length - 1}
            />}
          {analysisActive && exploreMode && (
            <button type="button" onClick={exitExploreMode}
              className="w-full min-h-[44px] rounded-lg border border-[#81b64c]/40 bg-[#81b64c]/15 hover:bg-[#81b64c]/25 px-3 py-2 text-xs font-bold text-[#a5ce76] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]">
              Return to game
            </button>
          )}
        </>}
        tools={<>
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

          <div className="w-full">
            <MoveTree openingName={opening?.name} nodes={treeNodes} activeId={selectedTreeId} onSelect={selectTreeNode} />
          </div>
        </>}
      />

      <SettingsSheet
        open={showSettings}
        onClose={() => setShowSettings(false)}
        onFlipBoard={toggleOrientation}
        actions={[{
          label: "Re-analyze",
          onClick: retryAnalysis,
          disabled: Boolean(chessComRunning) || gameHook.status === "streaming",
        }]}
        useLlm={useLlm}
        onToggleLlm={setUseLlm}
        multipv={multipv}
        onMultipvChange={setMultipv}
        movetimeMs={movetimeMs}
        onMovetimeChange={setMovetimeMs}
        analysisOn={analysisOn}
        onAnalysisOnChange={setAnalysisOn}
        evalPlacement={evalPlacement}
        onEvalPlacementChange={setEvalPlacement}
        loaderAnimation={loaderAnimation}
        onLoaderAnimationChange={setLoaderAnimation}
      />

      {meta?.pgn && (
        <ShareGameModal
          open={shareOpen}
          onClose={() => setShareOpen(false)}
          pgn={meta.pgn}
          moves={moves}
          fens={mainFens}
          white={whitePlayer}
          black={blackPlayer}
          openingName={opening?.name || meta.openingName}
          openingEco={meta.openingEco}
        />
      )}
    </div>
  );
}
