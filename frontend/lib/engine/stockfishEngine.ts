export interface EngineLine {
  multipv: number;
  depth: number;
  cp: number | null;   // centipawns, White's point of view
  mate: number | null; // moves to mate, positive = White mates
  pv: string[];        // UCI moves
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
  onUpdate?: (lines: EngineLine[], depth: number) => void;
  isStale?: () => boolean;
}

export type EngineKind = "lite" | "full";

const SCRIPT: Record<EngineKind, string> = {
  lite: "/engines/stockfish-19-lite-single.js",
  full: "/engines/stockfish-19-single.js",
};

export class StockfishEngine {
  private worker: Worker | null = null;
  private listeners = new Set<(line: string) => void>();
  private queue: Promise<unknown> = Promise.resolve();
  private initPromise: Promise<void> | null = null;

  constructor(private kind: EngineKind = "lite", private hashMb: number = 16) {}

  private send(cmd: string): void {
    this.worker?.postMessage(cmd);
  }

  private waitFor(prefix: string, onLine?: (line: string) => void): Promise<string> {
    return new Promise((resolve) => {
      const listener = (line: string) => {
        onLine?.(line);
        if (line.startsWith(prefix)) {
          this.listeners.delete(listener);
          resolve(line);
        }
      };
      this.listeners.add(listener);
    });
  }

  init(): Promise<void> {
    if (this.initPromise) return this.initPromise;
    this.initPromise = (async () => {
      this.worker = new Worker(SCRIPT[this.kind]);
      this.worker.onmessage = (e: MessageEvent) => {
        const line = typeof e.data === "string" ? e.data : String(e.data);
        this.listeners.forEach((l) => l(line));
      };
      let p = this.waitFor("uciok");
      this.send("uci");
      await p;
      this.send(`setoption name Hash value ${this.hashMb}`);
      p = this.waitFor("readyok");
      this.send("isready");
      await p;
      this.send("ucinewgame");
    })();
    return this.initPromise;
  }

  analyze(fen: string, opts: AnalyzeOptions): Promise<EngineEval> {
    const p = this.queue.then(() => this.run(fen, opts));
    this.queue = p.catch(() => undefined);
    return p;
  }

  private async run(fen: string, opts: AnalyzeOptions): Promise<EngineEval> {
    await this.init();
    if (opts.isStale?.()) return { fen, bestMove: "", depth: 0, cp: null, mate: null, pv: [], lines: [], nps: 0, ms: 0 };
    const multipv = opts.multipv ?? 1;
    const sign = fen.split(" ")[1] === "b" ? -1 : 1; // UCI scores are from the side to move
    const lines = new Map<number, EngineLine>();
    let nps = 0;
    const t0 = performance.now();

    this.send(`setoption name MultiPV value ${multipv}`);
    this.send(`position fen ${fen}`);
    const done = this.waitFor("bestmove", (line) => {
      if (!line.startsWith("info ")) return;
      const t = line.split(" ");
      const si = t.indexOf("score");
      const di = t.indexOf("depth");
      if (si < 0 || di < 0) return;
      const kind = t[si + 1];
      const val = Number(t[si + 2]);
      const bound = t[si + 3];
      if (bound === "lowerbound" || bound === "upperbound") return;
      const mi = t.indexOf("multipv");
      const mpv = mi >= 0 ? Number(t[mi + 1]) : 1;
      const ni = t.indexOf("nps");
      if (ni >= 0) nps = Number(t[ni + 1]) || nps;
      const pi = t.indexOf("pv");
      lines.set(mpv, {
        multipv: mpv,
        depth: Number(t[di + 1]),
        cp: kind === "cp" ? val * sign : null,
        mate: kind === "mate" ? val * sign : null,
        pv: pi >= 0 ? t.slice(pi + 1) : [],
      });
      if (opts.onUpdate && mpv === multipv) opts.onUpdate([...lines.values()].sort((a, b) => a.multipv - b.multipv), Number(t[di + 1]));
    });
    let go = `go movetime ${opts.movetimeMs}`;
    if (opts.depth) go += ` depth ${opts.depth}`;
    this.send(go);
    const bestLine = await done;

    const ordered = [...lines.values()].sort((a, b) => a.multipv - b.multipv);
    const main = ordered[0];
    return {
      fen,
      bestMove: bestLine.split(" ")[1] ?? "",
      depth: main?.depth ?? 0,
      cp: main ? main.cp : 0,
      mate: main ? main.mate : null,
      pv: main?.pv ?? [],
      lines: ordered,
      nps,
      ms: Math.round(performance.now() - t0),
    };
  }

  stop(): void {
    this.send("stop");
  }

  terminate(): void {
    this.worker?.terminate();
    this.worker = null;
    this.initPromise = null;
    this.listeners.clear();
  }
}
