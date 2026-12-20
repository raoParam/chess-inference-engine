"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Chess } from "chess.js";
import NavigationShell from "@/components/NavigationShell";
import ChessBoard from "@/components/ChessBoard";
import BotAvatar from "@/components/BotAvatar";
import { AnalysisPlayerRow } from "@/components/AnalysisWorkspace";
import { useChessCom } from "@/lib/ChessComContext";
import { StockfishEngine } from "@/lib/engine/stockfishEngine";
import {
  BOTS,
  TIME_FORMATS,
  configureBotEngine,
  formatClockSeconds,
  pickBotMove,
  type BotProfile,
} from "@/lib/bots/botConfig";

interface PlayedMove {
  san: string;
  uci: string;
  from: string;
  to: string;
  fenAfter: string;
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
  const { username, profile } = useChessCom();

  const initialBot = useMemo(() => {
    const param = searchParams.get("bot")?.toLowerCase();
    return BOTS.find((b) => b.id === param) ?? BOTS[0];
  }, [searchParams]);

  const [selectedBot, setSelectedBot] = useState<BotProfile>(initialBot);
  const [selectedTimeId, setSelectedTimeId] = useState<string>("5+0");
  const [sideChoice, setSideChoice] = useState<"white" | "black" | "random">("white");
  const [playerColor, setPlayerColor] = useState<"white" | "black">("white");
  const [boardOrientation, setBoardOrientation] = useState<"white" | "black">("white");

  const [gameStarted, setGameStarted] = useState(false);
  const [fen, setFen] = useState("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
  const [moves, setMoves] = useState<PlayedMove[]>([]);
  const [outcome, setOutcome] = useState<GameOutcome | null>(null);
  const [botThinking, setBotThinking] = useState(false);

  const [whiteTime, setWhiteTime] = useState<number | null>(300);
  const [blackTime, setBlackTime] = useState<number | null>(300);

  const engineRef = useRef<StockfishEngine | null>(null);
  const gameIdRef = useRef(0);
  const chessRef = useRef(new Chess());
  const movesListRef = useRef<HTMLDivElement>(null);

  const timeFormat = useMemo(
    () => TIME_FORMATS.find((t) => t.id === selectedTimeId) ?? TIME_FORMATS[0],
    [selectedTimeId]
  );

  useEffect(() => {
    setSelectedBot(initialBot);
  }, [initialBot]);

  useEffect(() => {
    return () => {
      gameIdRef.current++;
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
    async (currentFen: string, bot: BotProfile, activeGameId: number, increment: number) => {
      setBotThinking(true);
      try {
        if (!engineRef.current) {
          engineRef.current = new StockfishEngine("lite", 16);
        }
        await configureBotEngine(engineRef.current, bot);
        if (gameIdRef.current !== activeGameId) return;

        const [minThink, maxThink] = bot.thinkMs;
        const delayMs = minThink + Math.random() * (maxThink - minThink);
        const start = performance.now();
        const uci = await pickBotMove(
          engineRef.current,
          currentFen,
          bot,
          () => gameIdRef.current !== activeGameId
        );
        if (gameIdRef.current !== activeGameId || !uci) return;

        const elapsed = performance.now() - start;
        if (elapsed < delayMs) {
          await new Promise((r) => setTimeout(r, delayMs - elapsed));
        }
        if (gameIdRef.current !== activeGameId) return;

        const board = chessRef.current;
        if (board.fen() !== currentFen || board.isGameOver()) return;

        const movingTurn = board.turn();
        const mv = board.move({
          from: uci.slice(0, 2),
          to: uci.slice(2, 4),
          promotion: uci.length > 4 ? (uci[4] as "q" | "r" | "b" | "n") : undefined,
        });
        if (!mv) return;

        const nextFen = board.fen();
        setFen(nextFen);
        setMoves((prev) => [
          ...prev,
          { san: mv.san, uci: mv.from + mv.to + (mv.promotion || ""), from: mv.from, to: mv.to, fenAfter: nextFen },
        ]);

        if (increment > 0) {
          if (movingTurn === "w") setWhiteTime((t) => (t === null ? null : t + increment));
          else setBlackTime((t) => (t === null ? null : t + increment));
        }

        const resolved = resolveOutcome(board);
        if (resolved) setOutcome(resolved);
      } finally {
        if (gameIdRef.current === activeGameId) {
          setBotThinking(false);
        }
      }
    },
    []
  );

  const startGame = useCallback(
    (botOverride?: BotProfile) => {
      const bot = botOverride ?? selectedBot;
      const activeId = ++gameIdRef.current;
      const resolvedColor: "white" | "black" =
        sideChoice === "random" ? (Math.random() < 0.5 ? "white" : "black") : sideChoice;

      const fresh = new Chess();
      chessRef.current = fresh;
      setSelectedBot(bot);
      setPlayerColor(resolvedColor);
      setBoardOrientation(resolvedColor);
      setFen(fresh.fen());
      setMoves([]);
      setOutcome(null);
      setBotThinking(false);
      setWhiteTime(timeFormat.initialSeconds);
      setBlackTime(timeFormat.initialSeconds);
      setGameStarted(true);

      if (resolvedColor === "black") {
        void triggerBotTurn(fresh.fen(), bot, activeId, timeFormat.incrementSeconds);
      }
    },
    [selectedBot, sideChoice, timeFormat, triggerBotTurn]
  );

  // Active clock countdown when game is in progress & timed
  useEffect(() => {
    if (!gameStarted || outcome || timeFormat.initialSeconds === null) return;
    const turn = chessRef.current.turn();
    const interval = window.setInterval(() => {
      if (turn === "w") {
        setWhiteTime((prev) => {
          if (prev === null) return null;
          const next = Math.max(0, prev - 0.1);
          if (next <= 0) {
            gameIdRef.current++;
            setBotThinking(false);
            setOutcome({ result: "0-1", reason: "Time out" });
          }
          return next;
        });
      } else {
        setBlackTime((prev) => {
          if (prev === null) return null;
          const next = Math.max(0, prev - 0.1);
          if (next <= 0) {
            gameIdRef.current++;
            setBotThinking(false);
            setOutcome({ result: "1-0", reason: "Time out" });
          }
          return next;
        });
      }
    }, 100);
    return () => window.clearInterval(interval);
  }, [gameStarted, outcome, fen, timeFormat.initialSeconds]);

  const handlePlayerDrop = useCallback(
    (sourceSquare: string, targetSquare: string, promotion?: "q" | "r" | "b" | "n"): boolean => {
      if (!gameStarted || outcome || botThinking) return false;
      const board = chessRef.current;
      const expectedTurn = playerColor === "white" ? "w" : "b";
      if (board.turn() !== expectedTurn) return false;

      try {
        const mv = board.move({ from: sourceSquare, to: targetSquare, promotion });
        if (!mv) return false;

        const nextFen = board.fen();
        setFen(nextFen);
        setMoves((prev) => [
          ...prev,
          { san: mv.san, uci: mv.from + mv.to + (mv.promotion || ""), from: mv.from, to: mv.to, fenAfter: nextFen },
        ]);

        if (timeFormat.incrementSeconds > 0) {
          if (expectedTurn === "w") setWhiteTime((t) => (t === null ? null : t + timeFormat.incrementSeconds));
          else setBlackTime((t) => (t === null ? null : t + timeFormat.incrementSeconds));
        }

        const resolved = resolveOutcome(board);
        if (resolved) {
          setOutcome(resolved);
          return true;
        }

        void triggerBotTurn(nextFen, selectedBot, gameIdRef.current, timeFormat.incrementSeconds);
        return true;
      } catch {
        return false;
      }
    },
    [gameStarted, outcome, botThinking, playerColor, timeFormat.incrementSeconds, selectedBot, triggerBotTurn]
  );

  const handleResign = () => {
    if (!gameStarted || outcome) return;
    gameIdRef.current++;
    setBotThinking(false);
    setOutcome({
      result: playerColor === "white" ? "0-1" : "1-0",
      reason: "Resignation",
    });
  };

  const handleAnalyzeAfterGame = () => {
    if (moves.length === 0) return;
    const playerName = profile?.name || username || "You";
    const whiteName = playerColor === "white" ? playerName : `${selectedBot.name} (Bot)`;
    const blackName = playerColor === "black" ? playerName : `${selectedBot.name} (Bot)`;
    const whiteElo = playerColor === "white" ? "?" : String(selectedBot.rating);
    const blackElo = playerColor === "black" ? "?" : String(selectedBot.rating);
    const resultTag = outcome?.result || "*";

    const moveTokens: string[] = [];
    for (let i = 0; i < moves.length; i++) {
      if (i % 2 === 0) moveTokens.push(`${Math.floor(i / 2) + 1}.`);
      moveTokens.push(moves[i].san);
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

    const gameId = `bot-${selectedBot.id}-${Date.now()}`;
    sessionStorage.setItem(
      "analysis_meta",
      JSON.stringify({
        pgn,
        gameId,
        useLlm: true,
        userProvider: "gemini",
        isFast: true,
        white: {
          username: whiteName,
          rating: playerColor === "black" ? selectedBot.rating : undefined,
        },
        black: {
          username: blackName,
          rating: playerColor === "white" ? selectedBot.rating : undefined,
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
    rating: playerColor === "white" ? undefined : selectedBot.rating,
    clock: formatClockSeconds(whiteTime),
    avatar: playerColor === "white" ? profile?.avatar : `/bots/${selectedBot.name}.png`,
  };
  const blackRow = {
    name: playerColor === "black" ? playerDisplayName : `${selectedBot.name} (${selectedBot.tier})`,
    rating: playerColor === "black" ? undefined : selectedBot.rating,
    clock: formatClockSeconds(blackTime),
    avatar: playerColor === "black" ? profile?.avatar : `/bots/${selectedBot.name}.png`,
  };

  const pairedMoves: Array<{ num: number; white?: string; black?: string }> = [];
  for (let i = 0; i < moves.length; i += 2) {
    pairedMoves.push({ num: i / 2 + 1, white: moves[i]?.san, black: moves[i + 1]?.san });
  }

  return (
    <NavigationShell>
      <div className="flex-1 w-full max-w-[1440px] mx-auto p-3 sm:p-5 flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl sm:text-2xl font-extrabold text-white">Play vs Bots</h1>
            <p className="text-xs sm:text-sm text-[#9e9b94]">
              Challenge our AI personalities with no live engine hints, then review your game afterward.
            </p>
          </div>
          {gameStarted && (
            <button
              type="button"
              onClick={() => {
                gameIdRef.current++;
                setBotThinking(false);
                setGameStarted(false);
              }}
              className="rounded-xl border border-[#484541] bg-[#262522] hover:bg-[#363430] px-3.5 py-2 text-xs font-bold text-[#e0deda]"
            >
              Change Bot / Setup
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1.4fr)_minmax(320px,400px)] gap-5 items-start">
          {/* Board Column (NO eval bar / NO engine hints during game) */}
          <div className="flex flex-col items-center gap-2 w-full">
            <div className="w-full max-w-[640px]">
              <AnalysisPlayerRow
                color={boardOrientation === "white" ? "black" : "white"}
                player={boardOrientation === "white" ? blackRow : whiteRow}
              />
            </div>

            <div className="w-full max-w-[640px]">
              <ChessBoard
                id="play-bot-board"
                position={fen}
                lastMove={lastMove}
                boardOrientation={boardOrientation}
                onPieceDrop={handlePlayerDrop}
                mode="interactive"
                gameResult={outcome?.result}
              />
            </div>

            <div className="w-full max-w-[640px]">
              <AnalysisPlayerRow
                color={boardOrientation}
                player={boardOrientation === "white" ? whiteRow : blackRow}
              />
            </div>
          </div>

          {/* Right Panel: Setup or Active Match Controls */}
          <div className="rounded-2xl border border-[#363430] bg-[#262522] p-4 sm:p-5 flex flex-col gap-4">
            {!gameStarted ? (
              <>
                <div>
                  <h2 className="text-sm font-bold text-white mb-2.5">Choose your opponent</h2>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-2">
                    {BOTS.map((bot) => {
                      const active = selectedBot.id === bot.id;
                      return (
                        <button
                          key={bot.id}
                          type="button"
                          onClick={() => setSelectedBot(bot)}
                          className={`text-left rounded-xl border p-3 flex items-start gap-3 transition-colors ${
                            active
                              ? "border-[#81b64c] bg-[#2c3b23]"
                              : "border-[#363430] bg-[#1b1a17] hover:border-[#5a564f]"
                          }`}
                        >
                          <BotAvatar bot={bot} className="size-12" />
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-sm text-white truncate">{bot.name}</span>
                              <span className="text-xs font-mono font-bold text-[#a5ce76] shrink-0">
                                {bot.rating}
                              </span>
                            </div>
                            <span
                              className="inline-block text-[10px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded mt-0.5"
                              style={{ backgroundColor: `${bot.accent}22`, color: bot.accent }}
                            >
                              {bot.tier}
                            </span>
                            <p className="text-xs text-[#a8a6a2] mt-1 leading-snug">{bot.tagline}</p>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[#9e9b94] mb-2">Play as</h3>
                  <div className="grid grid-cols-3 gap-2">
                    {(["white", "random", "black"] as const).map((side) => (
                      <button
                        key={side}
                        type="button"
                        onClick={() => setSideChoice(side)}
                        className={`py-2 rounded-xl border text-xs font-bold capitalize transition-colors ${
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
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[#9e9b94] mb-2">Time control</h3>
                  <div className="grid grid-cols-3 sm:grid-cols-4 lg:grid-cols-3 gap-1.5">
                    {TIME_FORMATS.map((tf) => (
                      <button
                        key={tf.id}
                        type="button"
                        onClick={() => setSelectedTimeId(tf.id)}
                        className={`py-2 px-2 rounded-xl border text-center transition-colors ${
                          selectedTimeId === tf.id
                            ? "border-[#81b64c] bg-[#81b64c]/20 text-white"
                            : "border-[#363430] bg-[#1b1a17] text-[#b9b6af] hover:text-white"
                        }`}
                      >
                        <div className="text-xs font-bold">{tf.label}</div>
                        <div className="text-[10px] text-[#8e8b84]">{tf.category}</div>
                      </button>
                    ))}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => startGame()}
                  className="w-full py-3 rounded-xl bg-[#81b64c] hover:bg-[#72a342] text-white font-extrabold text-sm shadow-lg transition active:scale-[0.99]"
                >
                  Play vs {selectedBot.name} ({selectedBot.rating})
                </button>
              </>
            ) : (
              <>
                <div className="flex items-center gap-3 pb-3 border-b border-[#363430]">
                  <BotAvatar bot={selectedBot} className="size-12" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-white">{selectedBot.name}</span>
                      <span className="text-xs font-mono font-bold text-[#a5ce76]">{selectedBot.rating}</span>
                    </div>
                    <p className="text-xs text-[#9e9b94] truncate">
                      {botThinking ? `${selectedBot.name} is thinking…` : selectedBot.tier}
                    </p>
                  </div>
                </div>

                {outcome && (
                  <div className="rounded-xl border border-[#81b64c]/40 bg-[#1b1a17] p-3.5 flex flex-col gap-2.5">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-extrabold text-white">{outcome.reason}</span>
                      <span className="font-mono text-sm font-black text-[#a5ce76]">{outcome.result}</span>
                    </div>
                    <button
                      type="button"
                      onClick={handleAnalyzeAfterGame}
                      disabled={moves.length === 0}
                      className="w-full py-2.5 rounded-xl bg-[#81b64c] hover:bg-[#72a342] disabled:opacity-50 text-white text-sm font-extrabold transition"
                    >
                      Analyze Game
                    </button>
                  </div>
                )}

                <div
                  ref={movesListRef}
                  className="h-56 overflow-y-auto rounded-xl border border-[#363430] bg-[#1b1a17] p-2.5 text-xs font-mono"
                >
                  {pairedMoves.length === 0 ? (
                    <div className="h-full grid place-items-center text-[#7d7a73]">
                      {playerColor === "white" ? "Make your opening move" : `${selectedBot.name} is opening…`}
                    </div>
                  ) : (
                    <div className="grid grid-cols-[34px_1fr_1fr] gap-y-1">
                      {pairedMoves.map((row) => (
                        <React.Fragment key={row.num}>
                          <span className="text-[#7d7a73]">{row.num}.</span>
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
                    className="py-2.5 rounded-xl border border-[#363430] bg-[#1b1a17] hover:bg-[#302e2a] text-xs font-bold text-[#d1cec7]"
                  >
                    Flip Board
                  </button>
                  {outcome ? (
                    <button
                      type="button"
                      onClick={() => startGame()}
                      className="py-2.5 rounded-xl border border-[#81b64c]/40 bg-[#81b64c]/15 hover:bg-[#81b64c]/25 text-xs font-bold text-[#a5ce76]"
                    >
                      Rematch
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={handleResign}
                      className="py-2.5 rounded-xl border border-red-500/30 bg-red-950/25 hover:bg-red-950/45 text-xs font-bold text-[#f3a59a]"
                    >
                      Resign
                    </button>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </NavigationShell>
  );
}

export default function PlayBotsPage(): React.JSX.Element {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#161512]" />}>
      <PlayBotsContent />
    </Suspense>
  );
}
