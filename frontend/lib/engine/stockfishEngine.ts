import { Chess } from "chess.js";

export interface EngineLine {
  multipv: number;
  depth: number;
  cp: number | null;
  mate: number | null;
  pv: string[];
  sans: string[];
}

export interface EngineEval {
  fen: string;
  bestMove: string;
  depth: number;
  cp: number | null;
  mate: number | null;
  pv: string[];
  lines: EngineLine[];
  nps: number;
  ms: number;
}

export interface AnalyzeOptions {
  movetimeMs: number;
  multipv?: number;
  depth?: number;
  searchMove?: string;
  onUpdate?: (lines: EngineLine[], depth: number) => void;
  isStale?: () => boolean;
}

export type EngineKind = "lite" | "full";

const SCRIPT: Record<EngineKind, string> = {
  lite: "/engines/stockfish-19-lite-single.js",
  full: "/engines/stockfish-19-single.js",
};

interface ActiveSearch {
  id: number;
  fen: string;
  resolve: (line: string) => void;
  settled: boolean;
}

export class StockfishEngine {
  private worker: Worker | null = null;
  private initPromise: Promise<void> | null = null;
  private queue: Promise<void> = Promise.resolve();
  private activeSearch: ActiveSearch | null = null;
  private searchSequence = 0;
  private updateRafId: number | null = null;

  constructor(private kind: EngineKind = "lite", private hashMb: number = 16) {}

  private send(cmd: string): void {
    this.worker?.postMessage(cmd);
  }

  private resetWorker(): void {
    this.worker?.terminate();
    this.worker = null;
    this.initPromise = null;
  }

  private init(): Promise<void> {
    if (this.initPromise) return this.initPromise;
    this.initPromise = (async () => {
      this.worker = new Worker(SCRIPT[this.kind]);
      this.worker.onmessage = (event: MessageEvent) => {
        const line = typeof event.data === "string" ? event.data : String(event.data);
        const search = this.activeSearch;
        if (!search) return;
        search.fen;
        if (line.startsWith("bestmove")) {
          search.resolve(line);
        }
      };

      await new Promise<void>((resolve, reject) => {
        const timeout = window.setTimeout(() => reject(new Error("Stockfish UCI initialization timed out")), 10000);
        const listener = (event: MessageEvent) => {
          const line = typeof event.data === "string" ? event.data : String(event.data);
          if (line === "uciok") {
            window.clearTimeout(timeout);
            this.worker?.removeEventListener("message", listener);
            resolve();
          }
        };
        this.worker?.addEventListener("message", listener);
        this.send("uci");
      }).catch((error) => {
        this.resetWorker();
        throw error;
      });

      this.send(`setoption name Hash value ${this.hashMb}`);
      await new Promise<void>((resolve, reject) => {
        const timeout = window.setTimeout(() => reject(new Error("Stockfish ready timed out")), 10000);
        const listener = (event: MessageEvent) => {
          const line = typeof event.data === "string" ? event.data : String(event.data);
          if (line === "readyok") {
            window.clearTimeout(timeout);
            this.worker?.removeEventListener("message", listener);
            resolve();
          }
        };
        this.worker?.addEventListener("message", listener);
        this.send("isready");
      }).catch((error) => {
        this.resetWorker();
        throw error;
      });

      this.send("ucinewgame");
    })();
    return this.initPromise;
  }

  private parsePvs(fen: string, infoLines: string[]): Map<number, EngineLine> {
    const sign = fen.split(" ")[1] === "b" ? -1 : 1;
    const lines = new Map<number, EngineLine>();

    for (const line of infoLines) {
      if (!line.startsWith("info ")) continue;
      const tokens = line.split(/\s+/);
      const scoreIndex = tokens.indexOf("score");
      const depthIndex = tokens.indexOf("depth");
      if (scoreIndex < 0 || depthIndex < 0) continue;
      const bound = tokens[scoreIndex + 3];
      if (bound === "lowerbound" || bound === "upperbound") continue;

      const kind = tokens[scoreIndex + 1];
      const value = Number(tokens[scoreIndex + 2]);
      const multipvIndex = tokens.indexOf("multipv");
      const pvIndex = tokens.indexOf("pv");
      if (pvIndex < 0) continue;

      const multipv = multipvIndex >= 0 ? Number(tokens[multipvIndex + 1]) : 1;
      const pv = tokens.slice(pvIndex + 1).filter(Boolean);
      if (pv.length === 0) continue;

      const chess = new Chess(fen);
      const sans: string[] = [];
      let valid = true;
      for (const uci of pv) {
        if (uci.length < 4) {
          valid = false;
          break;
        }
        try {
          const move = chess.move({
            from: uci.slice(0, 2),
            to: uci.slice(2, 4),
            promotion: uci.length > 4 ? uci[4] : undefined,
          });
          if (!move) {
            valid = false;
            break;
          }
          sans.push(move.san);
        } catch {
          valid = false;
          break;
        }
      }
      if (!valid) continue;

      lines.set(multipv, {
        multipv,
        depth: Number(tokens[depthIndex + 1]),
        cp: kind === "cp" ? value * sign : null,
        mate: kind === "mate" ? value * sign : null,
        pv,
        sans,
      });
    }

    return lines;
  }

  private stopActiveSearch(): Promise<void> {
    const search = this.activeSearch;
    if (!search) return Promise.resolve();
    if (search.settled) {
      this.activeSearch = null;
      return Promise.resolve();
    }

    this.send("stop");
    return new Promise<void>((resolve) => {
      const timeout = window.setTimeout(() => {
        if (!search.settled) {
          search.resolve("");
        }
        this.resetWorker();
        resolve();
      }, 500);

      const originalResolve = search.resolve;
      search.resolve = (line: string) => {
        window.clearTimeout(timeout);
        originalResolve(line);
        resolve();
      };
    }).finally(() => {
      if (this.activeSearch === search) this.activeSearch = null;
    });
  }

  setOptions(options: Record<string, string | number | boolean>): Promise<void> {
    const task = this.queue.then(async () => {
      await this.init();
      await this.stopActiveSearch();
      for (const [name, value] of Object.entries(options)) {
        this.send(`setoption name ${name} value ${value}`);
      }
      this.send("ucinewgame");
    });
    this.queue = task.then(() => undefined, () => undefined);
    return task;
  }

  analyze(fen: string, opts: AnalyzeOptions): Promise<EngineEval> {
    const task = this.queue.then(async () => {
      await this.init();
      await this.stopActiveSearch();
      if (opts.isStale?.()) return this.emptyResult(fen);
      return this.run(fen, opts);
    });
    this.queue = task.then(() => undefined, () => undefined);
    return task;
  }

  private emptyResult(fen: string): EngineEval {
    return {
      fen,
      bestMove: "",
      depth: 0,
      cp: null,
      mate: null,
      pv: [],
      lines: [],
      nps: 0,
      ms: 0,
    };
  }

  private async run(fen: string, opts: AnalyzeOptions): Promise<EngineEval> {
    await this.init();
    if (opts.isStale?.()) return this.emptyResult(fen);

    const id = ++this.searchSequence;
    const multipv = opts.multipv ?? 1;
    const infoLines: string[] = [];
    let nps = 0;
    const t0 = performance.now();

    const bestmovePromise = new Promise<string>((resolve) => {
      const search: ActiveSearch = {
        id,
        fen,
        settled: false,
        resolve: (line: string) => {
          if (search.settled) return;
          search.settled = true;
          resolve(line);
        },
      };
      this.activeSearch = search;

      this.worker!.onmessage = (event: MessageEvent) => {
        if (this.activeSearch !== search || search.settled) return;
        const line = typeof event.data === "string" ? event.data : String(event.data);
        if (line.startsWith("info ")) {
          infoLines.push(line);
          const npsIndex = line.split(/\s+/).indexOf("nps");
          if (npsIndex >= 0) {
            const tokens = line.split(/\s+/);
            nps = Number(tokens[npsIndex + 1]) || nps;
          }
          if (opts.onUpdate && !opts.isStale?.() && this.updateRafId === null) {
            this.updateRafId = requestAnimationFrame(() => {
              this.updateRafId = null;
              if (this.activeSearch !== search || opts.isStale?.()) return;
              const ordered = [...this.parsePvs(fen, infoLines).values()].sort((a, b) => a.multipv - b.multipv);
              if (ordered.length > 0) opts.onUpdate?.(ordered, ordered[0].depth);
            });
          }
        } else if (line.startsWith("bestmove")) {
          search.resolve(line);
        }
      };
    });

    this.send(`setoption name MultiPV value ${multipv}`);
    this.send(`position fen ${fen}`);
    this.send(`go movetime ${opts.movetimeMs}${opts.depth ? ` depth ${opts.depth}` : ""}${opts.searchMove ? ` searchmoves ${opts.searchMove}` : ""}`);

    const bestLine = await bestmovePromise;
    if (this.activeSearch?.id === id) this.activeSearch = null;
    this.cancelUpdateRaf();

    if (opts.isStale?.() || !bestLine.startsWith("bestmove")) return this.emptyResult(fen);

    const lines = this.parsePvs(fen, infoLines);
    const ordered = [...lines.values()].sort((a, b) => a.multipv - b.multipv);
    const bestMove = bestLine.split(/\s+/)[1] ?? "";
    const main = ordered.find(line => line.pv[0] === bestMove) ??
      [...this.parsePvs(fen, infoLines.filter(line => line.split(" pv ")[1]?.split(" ")[0] === bestMove)).values()].sort((a, b) => b.depth - a.depth)[0];
    const finalLines = main
      ? [{ ...main, multipv: 1 }, ...ordered.filter(line => line.pv[0] !== bestMove).map((line, index) => ({ ...line, multipv: index + 2 }))]
      : [];
    if (finalLines.length > 0) opts.onUpdate?.(finalLines, main?.depth ?? 0);

    return {
      fen,
      bestMove,
      depth: main?.depth ?? 0,
      cp: main?.cp ?? null,
      mate: main?.mate ?? null,
      pv: main?.pv ?? [],
      lines: finalLines,
      nps,
      ms: Math.round(performance.now() - t0),
    };
  }

  private cancelUpdateRaf(): void {
    if (this.updateRafId !== null && typeof cancelAnimationFrame !== "undefined") {
      cancelAnimationFrame(this.updateRafId);
      this.updateRafId = null;
    }
  }

  stop(): void {
    void this.stopActiveSearch();
  }

  terminate(): void {
    if (this.activeSearch) {
      this.activeSearch.resolve("");
      this.activeSearch = null;
    }
    this.cancelUpdateRaf();
    this.worker?.terminate();
    this.worker = null;
    this.initPromise = null;
  }
}
