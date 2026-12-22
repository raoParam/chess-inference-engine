"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Chess } from "chess.js";
import NavigationShell from "@/components/NavigationShell";
import ChessBoard from "@/components/ChessBoard";
import BotAvatar from "@/components/BotAvatar";
import { AnalysisHeader, AnalysisPlayerRow, AnalysisWorkspace } from "@/components/AnalysisWorkspace";
import { useChessCom } from "@/lib/ChessComContext";
import { getFallbackAvatarUrl } from "@/lib/avatars";
import { StockfishEngine } from "@/lib/engine/stockfishEngine";
import {
  BOTS,
  TIME_FORMATS,
  configureBotEngine,
  formatClockSeconds,
  pickBotMove,
  botThinkBudget,
  type TimeFormat,
  type BotProfile,
} from "@/lib/bots/botConfig";
import { saveBotGame } from "@/lib/bots/botStorage";
import { recordLearningActivity } from "@/lib/streak/learningStreak";
import { useOpeningName } from "@/lib/hooks/useOpeningName";

interface PlayedMove {
  san: string;
  uci: string;
  from: string;
  to: string;
  fenAfter: string;
  clockAfter: number | null;
}

function formatPgnClock(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  const hrs = Math.floor(total / 3600);
  const mins = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  return `${hrs}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

interface GameOutcome {
  result: "1-0" | "0-1" | "1/2-1/2";
  reason: string;
}

function resolveOutcome(chess: Chess): GameOutcome | null {
  if (chess.isCheckmate()) {
    const winner = chess.turn() === "w" ? "0-1" : "1-0";
    return { result: winner, reason: "Checkmate" };
  }
  if (chess.isStalemate()) return { result: "1/2-1/2", reason: "Stalemate" };
  if (chess.isThreefoldRepetition()) return { result: "1/2-1/2", reason: "Threefold repetition" };
  if (chess.isInsufficientMaterial()) return { result: "1/2-1/2", reason: "Insufficient material" };
  if (chess.isDraw()) return { result: "1/2-1/2", reason: "Draw" };
  return null;
}

function PlayBotsContent(): React.JSX.Element {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { username, profile, games: chessComGames } = useChessCom();
  const playerAvatar = getFallbackAvatarUrl(username || profile?.name || "You");

  const initialBot = useMemo(() => {
    const param = searchParams.get("bot")?.toLowerCase();
    return BOTS.find((b) => b.id === param) ?? BOTS[0];
  }, [searchParams]);
  const autoStart = searchParams.get("autostart") === "1";

  const [selectedBot, setSelectedBot] = useState<BotProfile>(initialBot);
  const [selectedTimeId, setSelectedTimeId] = useState<string>("5+0");
  const [sideChoice, setSideChoice] = useState<"white" | "black" | "random">("white");
  const [playerColor, setPlayerColor] = useState<"white" | "black">("white");
  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");

  const [gameStarted, setGameStarted] = useState(false);
  const [gameSessionId, setGameSessionId] = useState(0);
  const [fen, setFen] = useState("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
  const [moves, setMoves] = useState<PlayedMove[]>([]);
  const [outcome, setOutcome] = useState<GameOutcome | null>(null);
  const [botThinking, setBotThinking] = useState(false);
  const openingMoves = useMemo(() => moves.map(move => move.uci), [moves]);
  const opening = useOpeningName(openingMoves, gameStarted);

  const [whiteTime, setWhiteTime] = useState<number | null>(300);
  const [blackTime, setBlackTime] = useState<number | null>(300);

  const engineRef = useRef<StockfishEngine | null>(null);
  const gameIdRef = useRef(0);
  const savedGameIdRef = useRef<string | null>(null);
  const autoStartedRef = useRef(false);
  const chessRef = useRef(new Chess());
  const movesListRef = useRef<HTMLDivElement>(null);
  const clocksRef = useRef<{ w: number | null; b: number | null }>({ w: 300, b: 300 });
  const turnStartedAtRef = useRef(0);

  const remainingTime = useCallback((turn: "w" | "b") => {
    const remaining = clocksRef.current[turn];
    return remaining === null ? null : Math.max(0, remaining - (performance.now() - turnStartedAtRef.current) / 1000);
  }, []);

  const finishTurn = useCallback((turn: "w" | "b", increment: number, isPremove = false): number | null => {
    const remaining = clocksRef.current[turn];
    let updated: number | null = null;
    if (remaining !== null) {
      const elapsed = isPremove ? 0.01 : (performance.now() - turnStartedAtRef.current) / 1000;
      updated = Math.max(0, remaining - elapsed) + increment;
      clocksRef.current[turn] = updated;
      if (turn === "w") setWhiteTime(updated);
      else setBlackTime(updated);
    }
    turnStartedAtRef.current = performance.now();
    return updated;
  }, []);

  const timeFormat = useMemo(
    () => TIME_FORMATS.find((t) => t.id === selectedTimeId) ?? TIME_FORMATS[0],
    [selectedTimeId]
  );

  // Pull player's latest rating from their synced Chess.com games (prefer matching time category)
  const playerRating = useMemo<number | undefined>(() => {
    if (!username || chessComGames.length === 0) return undefined;
    const key = username.toLowerCase();
    const targetCategory = timeFormat.category.toLowerCase();
    const pickRating = (g: (typeof chessComGames)[number]) => {
      if (g.white?.username?.toLowerCase() === key && typeof g.white.rating === "number") return g.white.rating;
      if (g.black?.username?.toLowerCase() === key && typeof g.black.rating === "number") return g.black.rating;
      return undefined;
    };
    const sameCategory = chessComGames.find((g) => (g.time_class || "").toLowerCase() === targetCategory && pickRating(g) !== undefined);
    if (sameCategory) return pickRating(sameCategory);
    const anyGame = chessComGames.find((g) => pickRating(g) !== undefined);
    return anyGame ? pickRating(anyGame) : undefined;
  }, [username, chessComGames, timeFormat.category]);

  useEffect(() => {
    // Pre-warm Stockfish WASM worker so 1+0 bullet clocks don't lose time on first move
    if (!engineRef.current) {
      engineRef.current = new StockfishEngine("lite", 16);
      void engineRef.current.setOptions({}).catch(() => {});
    }
    const counter = gameIdRef;
    return () => {
      counter.current++;
      engineRef.current?.terminate();
      engineRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (movesListRef.current) {
      movesListRef.current.scrollTop = movesListRef.current.scrollHeight;
    }
  }, [moves.length]);

  const triggerBotTurn = useCallback(
    async (currentFen: string, bot: BotProfile, activeGameId: number, format: TimeFormat) => {
      const start = performance.now();
      setBotThinking(true);
      try {
        if (!engineRef.current) {
          engineRef.current = new StockfishEngine("lite", 16);
        }
        await configureBotEngine(engineRef.current, bot);
        if (gameIdRef.current !== activeGameId) return;

        const delayMs = botThinkBudget(bot, format, remainingTime(chessRef.current.turn()), currentFen);
        const uci = await pickBotMove(
          engineRef.current,
          currentFen,
          bot,
          delayMs,
          () => gameIdRef.current !== activeGameId
        );
        if (gameIdRef.current !== activeGameId || !uci) return;

        const elapsed = performance.now() - start;
        if (elapsed < delayMs) {
          await new Promise((r) => setTimeout(r, delayMs - elapsed));
        }
        if (gameIdRef.current !== activeGameId) return;

        const board = chessRef.current;
        if (board.fen() !== currentFen || board.isGameOver() || remainingTime(board.turn()) === 0) return;

        const movingTurn = board.turn();
        const mv = board.move({
          from: uci.slice(0, 2),
          to: uci.slice(2, 4),
          promotion: uci.length > 4 ? (uci[4] as "q" | "r" | "b" | "n") : undefined,
        });
        if (!mv) return;

        const nextFen = board.fen();
        const clockAfter = finishTurn(movingTurn, format.incrementSeconds);
        setFen(nextFen);
        setMoves((prev) => [
          ...prev,
          { san: mv.san, uci: mv.from + mv.to + (mv.promotion || ""), from: mv.from, to: mv.to, fenAfter: nextFen, clockAfter },
        ]);

        const resolved = resolveOutcome(board);
        if (resolved) setOutcome(resolved);
      } finally {
        if (gameIdRef.current === activeGameId) {
          setBotThinking(false);
        }
      }
    },
    [remainingTime, finishTurn]
  );

  const startGame = useCallback(
    (botOverride?: BotProfile) => {
      const bot = botOverride ?? selectedBot;
      const activeId = ++gameIdRef.current;
      const resolvedColor: "white" | "black" =
        sideChoice === "random" ? (Math.random() < 0.5 ? "white" : "black") : sideChoice;

      const fresh = new Chess();
      chessRef.current = fresh;
      savedGameIdRef.current = null;
      setSelectedBot(bot);
      setPlayerColor(resolvedColor);
      setBoardOrientation(resolvedColor);
      setFen(fresh.fen());
      setMoves([]);
      setOutcome(null);
      setBotThinking(false);
      clocksRef.current = { w: timeFormat.initialSeconds, b: timeFormat.initialSeconds };
      turnStartedAtRef.current = performance.now();
      setWhiteTime(timeFormat.initialSeconds);
      setBlackTime(timeFormat.initialSeconds);
      setGameSessionId(activeId);
      setGameStarted(true);

      if (resolvedColor === "black") {
        void triggerBotTurn(fresh.fen(), bot, activeId, timeFormat);
      }
    },
    [selectedBot, sideChoice, timeFormat, triggerBotTurn]
  );

  useEffect(() => {
    if (!autoStart || autoStartedRef.current) return;
    const id = requestAnimationFrame(() => {
      autoStartedRef.current = true;
      startGame(initialBot);
    });
    return () => cancelAnimationFrame(id);
  }, [autoStart, initialBot, startGame]);

  // Render the active clock from elapsed real time, including delayed browser ticks.
  useEffect(() => {
    if (!gameStarted || outcome || timeFormat.initialSeconds === null) return;
    const tick = () => {
      const turn = chessRef.current.turn();
      if (turn === "w") setWhiteTime(remainingTime(turn));
      else setBlackTime(remainingTime(turn));
    };
    const interval = window.setInterval(tick, 100);
    return () => window.clearInterval(interval);
  }, [gameStarted, outcome, timeFormat.initialSeconds, remainingTime]);

  // Resolve flag/timeout cleanly outside state updaters
  useEffect(() => {
    if (!gameStarted || outcome || timeFormat.initialSeconds === null) return;
    if (whiteTime !== null && whiteTime <= 0) {
      gameIdRef.current++;
      engineRef.current?.stop();
      const id = requestAnimationFrame(() => {
        setBotThinking(false);
        setOutcome({ result: "0-1", reason: "Time out" });
      });
      return () => cancelAnimationFrame(id);
    }
    if (blackTime !== null && blackTime <= 0) {
      gameIdRef.current++;
      engineRef.current?.stop();
      const id = requestAnimationFrame(() => {
        setBotThinking(false);
        setOutcome({ result: "1-0", reason: "Time out" });
      });
      return () => cancelAnimationFrame(id);
    }
  }, [gameStarted, outcome, whiteTime, blackTime, timeFormat.initialSeconds]);

  const handlePlayerDrop = useCallback(
    (sourceSquare: string, targetSquare: string, promotion?: "q" | "r" | "b" | "n", isPremove = false): boolean => {
      if (!gameStarted || outcome || (whiteTime !== null && whiteTime <= 0) || (blackTime !== null && blackTime <= 0)) return false;
      const board = chessRef.current;
      const expectedTurn = playerColor === "white" ? "w" : "b";
      if (board.turn() !== expectedTurn || remainingTime(expectedTurn) === 0) return false;

      try {
        const mv = board.move({ from: sourceSquare, to: targetSquare, promotion });
        if (!mv) return false;

        const nextFen = board.fen();
        const clockAfter = finishTurn(expectedTurn, timeFormat.incrementSeconds, isPremove);
        setFen(nextFen);
        setMoves((prev) => [
          ...prev,
          { san: mv.san, uci: mv.from + mv.to + (mv.promotion || ""), from: mv.from, to: mv.to, fenAfter: nextFen, clockAfter },
        ]);

        const resolved = resolveOutcome(board);
        if (resolved) {
          setOutcome(resolved);
          return true;
        }

        void triggerBotTurn(nextFen, selectedBot, gameIdRef.current, timeFormat);
        return true;
      } catch {
        return false;
      }
    },
    [gameStarted, outcome, whiteTime, blackTime, playerColor, timeFormat, selectedBot, triggerBotTurn, remainingTime, finishTurn]
  );

  const handleResign = () => {
    if (!gameStarted || outcome) return;
    gameIdRef.current++;
    engineRef.current?.stop();
    setBotThinking(false);
    setOutcome({
      result: playerColor === "white" ? "0-1" : "1-0",
      reason: "Resignation",
    });
  };

  const buildMatchData = useCallback(() => {
    const playerName = profile?.name || username || "You";
    const whiteName = playerColor === "white" ? playerName : `${selectedBot.name} (Bot)`;
    const blackName = playerColor === "black" ? playerName : `${selectedBot.name} (Bot)`;
    const whiteElo = playerColor === "white" ? (playerRating ? String(playerRating) : "?") : String(selectedBot.rating);
    const blackElo = playerColor === "black" ? (playerRating ? String(playerRating) : "?") : String(selectedBot.rating);
    const resultTag = outcome?.result || "*";

    const moveTokens: string[] = [];
    for (let i = 0; i < moves.length; i++) {
      if (i % 2 === 0) moveTokens.push(`${Math.floor(i / 2) + 1}.`);
      moveTokens.push(moves[i].san);
      if (moves[i].clockAfter !== null) {
        moveTokens.push(`{[%clk ${formatPgnClock(moves[i].clockAfter!)}]}`);
      }
    }
    if (resultTag !== "*") moveTokens.push(resultTag);

    const pgn = [
      `[Event "Chesslysis Bot Match"]`,
      `[Site "Chesslysis"]`,
      `[White "${whiteName}"]`,
      `[Black "${blackName}"]`,
      `[WhiteElo "${whiteElo}"]`,
      `[BlackElo "${blackElo}"]`,
      `[TimeControl "${timeFormat.pgnTimeControl}"]`,
      `[Result "${resultTag}"]`,
      ``,
      moveTokens.join(" "),
    ].join("\n");

    return { playerName, whiteName, blackName, pgn };
  }, [moves, outcome, playerColor, playerRating, profile?.name, selectedBot, timeFormat.pgnTimeControl, username]);

  // Persist completed bot game to localStorage once
  useEffect(() => {
    if (!outcome || moves.length === 0 || savedGameIdRef.current) return;
    const { playerName, pgn } = buildMatchData();
    const id = `bot-${selectedBot.id}-${Date.now()}`;
    savedGameIdRef.current = id;
    const playerResult: "win" | "loss" | "draw" =
      outcome.result === "1/2-1/2"
        ? "draw"
        : (outcome.result === "1-0") === (playerColor === "white")
          ? "win"
          : "loss";
    saveBotGame({
      id,
      pgn,
      botId: selectedBot.id,
      botName: selectedBot.name,
      botRating: selectedBot.rating,
      botTier: selectedBot.tier,
      playerName,
      playerUsername: username ?? undefined,
      playerRating: playerRating ?? null,
      playerColor,
      playerResult,
      result: outcome.result,
      reason: outcome.reason,
      timeControl: timeFormat.pgnTimeControl,
      timeCategory: timeFormat.category,
      playedAt: Date.now(),
    });
    void recordLearningActivity("bot_game", id, username);
  }, [outcome, moves.length, buildMatchData, playerColor, selectedBot, timeFormat, username]);

  const handleAnalyzeAfterGame = () => {
    if (moves.length === 0) return;
    const { whiteName, blackName, pgn } = buildMatchData();
    const gameId = savedGameIdRef.current || `bot-${selectedBot.id}-${Date.now()}`;
    savedGameIdRef.current = gameId;

    sessionStorage.setItem(
      "analysis_meta",
      JSON.stringify({
        pgn,
        gameId,
        chessComGameUuid: gameId,
        isBotGame: true,
        useLlm: true,
        userProvider: "gemini",
        isFast: true,
        white: {
          username: whiteName,
          rating: playerColor === "white" ? playerRating : selectedBot.rating,
          avatar: playerColor === "white" ? playerAvatar : `/bots/${selectedBot.name}.png`,
        },
        black: {
          username: blackName,
          rating: playerColor === "black" ? playerRating : selectedBot.rating,
          avatar: playerColor === "black" ? playerAvatar : `/bots/${selectedBot.name}.png`,
        },
      })
    );
    sessionStorage.removeItem("current_game_analysis");
    router.push(`/analyse/${encodeURIComponent(gameId)}`);
  };

  const lastMove = moves.length > 0 ? { from: moves[moves.length - 1].from, to: moves[moves.length - 1].to } : undefined;
  const playerDisplayName = profile?.name || username || "You";
  const whiteRow = {
    name: playerColor === "white" ? playerDisplayName : `${selectedBot.name} (${selectedBot.tier})`,
    rating: playerColor === "white" ? playerRating : selectedBot.rating,
    clock: formatClockSeconds(whiteTime),
    avatar: playerColor === "white" ? playerAvatar : `/bots/${selectedBot.name}.png`,
  };
  const blackRow = {
    name: playerColor === "black" ? playerDisplayName : `${selectedBot.name} (${selectedBot.tier})`,
    rating: playerColor === "black" ? playerRating : selectedBot.rating,
    clock: formatClockSeconds(blackTime),
    avatar: playerColor === "black" ? playerAvatar : `/bots/${selectedBot.name}.png`,
  };

  const pairedMoves: Array<{ num: number; white?: string; black?: string }> = [];
  for (let i = 0; i < moves.length; i += 2) {
    pairedMoves.push({ num: i / 2 + 1, white: moves[i]?.san, black: moves[i + 1]?.san });
  }

  return (
    <NavigationShell>
      <div className="flex-1 min-h-0 flex flex-col p-2 sm:p-4 lg:px-4 lg:py-2 max-w-7xl lg:max-w-[1440px] mx-auto w-full gap-3 lg:gap-2">
        <AnalysisHeader
          title="Play vs Bots"
          onFlipBoard={() => setBoardOrientation((o) => (o === "white" ? "black" : "white"))}
        />

        <AnalysisWorkspace
          opening={opening}
          board={<>
            <AnalysisPlayerRow
              color={boardOrientation === "white" ? "black" : "white"}
              player={boardOrientation === "white" ? blackRow : whiteRow}
            />
            <div className="w-full">
              <ChessBoard
                key={`play-bot-board-${gameStarted ? "live" : "setup"}-${gameSessionId}`}
                id={`play-bot-board-${gameStarted ? "live" : "setup"}-${gameSessionId}`}
                position={fen}
                lastMove={lastMove}
                boardOrientation={boardOrientation}
                onPieceDrop={handlePlayerDrop}
                mode={gameStarted && !outcome ? "interactive" : "review"}
                premoveColor={gameStarted && !outcome ? playerColor : undefined}
                premoveResetKey={gameSessionId}
                gameResult={outcome?.result}
              />
            </div>
            <AnalysisPlayerRow
              color={boardOrientation}
              player={boardOrientation === "white" ? whiteRow : blackRow}
            />
          </>}
          tools={
            <div className={`rounded-2xl border border-[#363430] bg-[#262522] p-3 sm:p-4 lg:p-5 flex flex-col gap-3 w-full ${!gameStarted ? "lg:max-h-[calc(100dvh-96px)] lg:overflow-hidden" : ""}`}>
              {gameStarted && (
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={() => {
                      gameIdRef.current++;
                      engineRef.current?.stop();
                      setBotThinking(false);
                      setGameStarted(false);
                    }}
                    className="min-h-[44px] rounded-xl border border-[#484541] bg-[#1b1a17] hover:bg-[#302e2a] px-3.5 py-2 text-xs font-bold text-[#e0deda] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                  >
                    Change Bot / Setup
                  </button>
                </div>
              )}
            {!gameStarted ? (
              <div className="flex flex-col gap-3 lg:flex-1 lg:min-h-0">
                {/* Mobile-first compact Play button + selected summary */}
                <div className="flex items-center justify-between gap-2 lg:hidden pb-2.5 border-b border-[#363430]">
                  <div className="min-w-0">
                    <p className="text-sm font-bold text-white truncate">
                      {selectedBot.name} <span className="font-mono text-xs text-[#a5ce76]">{selectedBot.rating}</span>
                    </p>
                    <p className="text-[11px] text-[#a8a6a2] line-clamp-2 leading-snug">{selectedBot.tagline}</p>
                    <p className="text-[11px] text-[#9e9b94] capitalize mt-0.5">
                      {timeFormat.label} · {sideChoice}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => startGame()}
                    className="shrink-0 min-h-[44px] px-5 py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] text-[#1d2817] font-extrabold text-xs shadow-lg transition active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
                  >
                    Play Now
                  </button>
                </div>

                <div className="flex flex-col gap-3 lg:flex-1 lg:min-h-0 lg:overflow-y-auto lg:pr-1 [scrollbar-width:thin]">
                <div>
                  <h2 className="text-xs sm:text-sm font-bold text-white mb-2">Choose your opponent</h2>
                  <div className="grid grid-cols-2 lg:grid-cols-1 gap-2">
                    {BOTS.map((bot) => {
                      const active = selectedBot.id === bot.id;
                      return (
                        <button
                          key={bot.id}
                          type="button"
                          aria-pressed={active}
                          onClick={() => setSelectedBot(bot)}
                          className={`text-left rounded-xl border p-2 lg:p-2.5 flex items-center lg:items-start gap-2 lg:gap-2.5 overflow-hidden transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                            active
                              ? "border-[#81b64c] bg-[#2c3b23]"
                              : "border-[#363430] bg-[#1b1a17] hover:border-[#5a564f]"
                          }`}
                        >
                          <BotAvatar bot={bot} className="size-9 sm:size-10 lg:size-11 shrink-0" />
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center justify-between gap-1">
                              <span className="font-bold text-xs lg:text-sm text-white truncate">{bot.name}</span>
                              <span className="text-[11px] lg:text-xs font-mono font-bold text-[#a5ce76] shrink-0">
                                {bot.rating}
                              </span>
                            </div>
                            <span
                              className="inline-block max-w-full truncate text-[9px] sm:text-[10px] font-bold uppercase tracking-normal sm:tracking-wider px-1.5 py-0.5 rounded mt-0.5"
                              style={{ backgroundColor: `${bot.accent}22`, color: bot.accent }}
                            >
                              {bot.tier}
                            </span>
                            <p className="hidden lg:block text-xs text-[#a8a6a2] mt-1 leading-snug">{bot.tagline}</p>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <h3 className="text-[11px] lg:text-xs font-bold uppercase tracking-wider text-[#9e9b94] mb-1.5">Play as</h3>
                  <div className="grid grid-cols-3 gap-1.5 lg:gap-2">
                    {(["white", "random", "black"] as const).map((side) => (
                      <button
                        key={side}
                        type="button"
                        aria-pressed={sideChoice === side}
                        onClick={() => setSideChoice(side)}
                        className={`min-h-[44px] py-2 rounded-xl border text-xs font-bold capitalize transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                          sideChoice === side
                            ? "border-[#81b64c] bg-[#81b64c]/20 text-white"
                            : "border-[#363430] bg-[#1b1a17] text-[#b9b6af] hover:text-white"
                        }`}
                      >
                        {side}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <h3 className="text-[11px] lg:text-xs font-bold uppercase tracking-wider text-[#9e9b94] mb-1.5">Time control</h3>
                  <div className="grid grid-cols-3 sm:grid-cols-4 lg:grid-cols-3 gap-1.5">
                    {TIME_FORMATS.map((tf) => (
                      <button
                        key={tf.id}
                        type="button"
                        aria-pressed={selectedTimeId === tf.id}
                        onClick={() => setSelectedTimeId(tf.id)}
                        className={`min-h-[44px] py-2 px-1.5 lg:px-2 rounded-xl border text-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                          selectedTimeId === tf.id
                            ? "border-[#81b64c] bg-[#81b64c]/20 text-white"
                            : "border-[#363430] bg-[#1b1a17] text-[#b9b6af] hover:text-white"
                        }`}
                      >
                        <div className="text-[11px] lg:text-xs font-bold">{tf.label}</div>
                        <div className="text-[10px] text-[#a8a6a2] truncate">{tf.category}</div>
                      </button>
                    ))}
                  </div>
                </div>
                </div>

                <div className="hidden lg:block shrink-0 pt-2 border-t border-[#363430]/70">
                  <button
                    type="button"
                    onClick={() => startGame()}
                    className="w-full min-h-[44px] py-3 rounded-xl bg-[#81b64c] hover:bg-[#72a342] text-[#1d2817] font-extrabold text-sm shadow-lg transition active:scale-[0.99] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
                  >
                    Play vs {selectedBot.name} ({selectedBot.rating})
                  </button>
                </div>
              </div>
            ) : (
              <>
                <div className="flex items-center gap-3 pb-3 border-b border-[#363430]">
                  <BotAvatar bot={selectedBot} className="size-12" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-white">{selectedBot.name}</span>
                      <span className="text-xs font-mono font-bold text-[#a5ce76]">{selectedBot.rating}</span>
                    </div>
                    <p role="status" aria-live="polite" className="text-xs text-[#9e9b94] truncate">
                      {botThinking ? `${selectedBot.name} is thinking…` : selectedBot.tier}
                    </p>
                  </div>
                </div>

                {outcome && (
                  <div
                    role="status"
                    aria-live="polite"
                    className="rounded-xl border border-[#81b64c]/40 bg-[#1b1a17] p-3.5 flex flex-col gap-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-extrabold text-white">{outcome.reason}</span>
                      <span className="font-mono text-sm font-black text-[#a5ce76] shrink-0">{outcome.result}</span>
                    </div>
                    <button
                      type="button"
                      onClick={handleAnalyzeAfterGame}
                      disabled={moves.length === 0}
                      className="w-full min-h-[44px] py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 text-[#1d2817] text-sm font-extrabold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#a5ce76]"
                    >
                      Analyze Game
                    </button>
                  </div>
                )}

                <div
                  ref={movesListRef}
                  className={`rounded-xl border border-[#363430] bg-[#1b1a17] text-xs font-mono transition-all ${
                    pairedMoves.length === 0 ? "px-3.5 py-4" : "max-h-48 sm:max-h-56 overflow-y-auto p-2.5"
                  }`}
                >
                  {pairedMoves.length === 0 ? (
                    <div className="flex items-center justify-center gap-2.5 text-[#a8a6a2]">
                      <span className="size-2 rounded-full bg-[#81b64c] shrink-0" aria-hidden="true" />
                      <span className="font-sans text-xs font-medium">
                        {playerColor === "white" ? "Your turn — make your opening move" : `${selectedBot.name} is opening…`}
                      </span>
                    </div>
                  ) : (
                    <div className="grid grid-cols-[34px_1fr_1fr] gap-y-1">
                      {pairedMoves.map((row) => (
                        <React.Fragment key={row.num}>
                          <span className="text-[#9e9b94] tabular-nums">{row.num}.</span>
                          <span className="text-[#e0deda] font-semibold">{row.white}</span>
                          <span className="text-[#e0deda] font-semibold">{row.black || ""}</span>
                        </React.Fragment>
                      ))}
                    </div>
                  )}
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setBoardOrientation((o) => (o === "white" ? "black" : "white"))}
                    className="min-h-[44px] py-2.5 rounded-xl border border-[#363430] bg-[#1b1a17] hover:bg-[#302e2a] text-xs font-bold text-[#d1cec7] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                  >
                    Flip Board
                  </button>
                  {outcome ? (
                    <button
                      type="button"
                      onClick={() => startGame()}
                      className="min-h-[44px] py-2.5 rounded-xl border border-[#81b64c]/40 bg-[#81b64c]/15 hover:bg-[#81b64c]/25 text-xs font-bold text-[#a5ce76] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                    >
                      Rematch
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={handleResign}
                      className="min-h-[44px] py-2.5 rounded-xl border border-red-500/30 bg-red-950/25 hover:bg-red-950/45 text-xs font-bold text-[#f3a59a] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-400"
                    >
                      Resign
                    </button>
                  )}
                </div>
              </>
            )}
          </div>
          }
        />
      </div>
    </NavigationShell>
  );
}

export default function PlayBotsPage(): React.JSX.Element {
  return (
    <Suspense
      fallback={
        <div
          role="status"
          aria-live="polite"
          className="min-h-screen bg-[#161512] flex items-center justify-center gap-2.5 text-sm text-[#c3c0b9]"
        >
          <span className="size-4 rounded-full border-2 border-[#81b64c]/30 border-t-[#81b64c] animate-spin" aria-hidden="true" />
          Loading bots…
        </div>
      }
    >
      <PlayBotsContent />
    </Suspense>
  );
}
